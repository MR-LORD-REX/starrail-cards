"""Exercise the synchronous character entry point without a client or remote files."""

import pytest
from character_fixtures import benchmark_for, enka_build, owner_build
from hsr_opt import BenchmarkResponse
from PIL import Image, ImageDraw
from pydantic import ValidationError

from starrail_cards.cards import render
from starrail_cards.cards.character.utils import artwork_groups
from starrail_cards.cards.utils import Canvas
from starrail_cards.errors import CardOptionError
from starrail_cards.i18n import catalog
from starrail_cards.models.options import CharacterOptions, Focus


@pytest.mark.parametrize("build, language", [(enka_build, "en"), (owner_build, "ja")])
@pytest.mark.parametrize(
    "template, benchmark, dimensions, show_uid, show_name",
    [
        (1, False, (1920, 800), True, True),
        (2, False, (1080, 1280), False, False),
        (1, True, (2020, 800), True, False),
        (2, True, (1080, 1400), False, True),
    ],
)
def test_character_layout_and_identity(
    monkeypatch, build, language, template, benchmark, dimensions, show_uid, show_name
):
    data = build()
    data.meta.language = language
    original = data.model_copy(deep=True)
    saved = benchmark_for(data).model_dump_json() if benchmark else None
    score = BenchmarkResponse.model_validate_json(saved) if saved else None
    options = CharacterOptions(
        template=template,
        benchmark=benchmark,
        benchmark_result=score,
        show_uid=show_uid,
        show_name=show_name,
    )
    labels = []
    draw_text = Canvas.text

    def record(canvas, x, y, text, *args, **kwargs):
        labels.append(text)
        return draw_text(canvas, x, y, text, *args, **kwargs)

    monkeypatch.setattr(Canvas, "text", record)
    image = render(data, artwork={}, options=options)
    assert isinstance(image, Image.Image)
    assert image.mode == "RGB" and image.size == dimensions
    assert any(data.uid in label for label in labels) is show_uid
    assert any(data.player.nickname in label for label in labels) is show_name
    assert data.character.name in labels
    assert data.character.light_cone.name in labels
    ui = catalog(language)
    assert ui["ATTRIBUTES"] in labels
    if benchmark:
        assert ui["DPS BENCHMARK"] in labels
        assert (ui["DMG DISTRIBUTION"] in labels) is (template == 1)
        assert {"88.20%", "A+", "3300.00", "75.5%", "B+"} <= set(labels)
        assert score.model_dump_json() == saved
    else:
        assert ui["DPS BENCHMARK"] not in labels
        assert {"3200.00", "162.0%", "16.8%"} <= set(labels)
    assert data == original


def test_offline_score_must_match_the_build_and_source():
    data = enka_build()
    wrong_character = benchmark_for(data).model_copy(update={"characterId": "1001"})
    wrong_provider = benchmark_for(owner_build())
    for score in (None, wrong_provider, wrong_character):
        with pytest.raises(CardOptionError):
            render(
                data,
                artwork={},
                options=CharacterOptions(benchmark=True, benchmark_result=score),
            )


def test_default_layout_handles_missing_gear_and_keeps_english_watermark(monkeypatch):
    data = owner_build()
    data.meta.language = "ja"
    data.character.light_cone = None
    data.character.relics.clear()
    data.character.stats.clear()
    data.character.traces.clear()
    signatures = []
    draw_text = ImageDraw.ImageDraw.text

    def record(draw, xy, text, *args, **kwargs):
        if text == "starrail-cards":
            signatures.append(kwargs["font"].getname())
        return draw_text(draw, xy, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", record)
    image = render(data)
    assert image.size == (1920, 800)
    assert signatures == [("DIN", "Bold")]


def test_character_downloads_skip_unused_splash_traces_and_packaged_stats():
    data = owner_build()
    char = data.character
    base = artwork_groups(data, options=CharacterOptions())
    assert (char.icon.gacha,) in base
    assert (char.traces[0].icon,) in base
    assert (char.stats["MaxHP"].icon,) not in base

    score = benchmark_for(data)
    options = CharacterOptions(
        artwork=Image.new("RGB", (16, 16)), benchmark=True, benchmark_result=score
    )
    groups = artwork_groups(data, options=options, score=score)
    assert (char.icon.gacha,) not in groups
    assert (char.traces[0].icon,) not in groups
    assert (char.light_cone.icon.image,) in groups
    assert all((member.icon,) in groups for member in score.teamUsed)
    assert len(groups) == len(set(groups))


@pytest.mark.parametrize("template, target", [(1, (224, 215)), (2, (715, 157))])
def test_custom_artwork_preserves_exif_and_uses_display_coordinates(template, target):
    # Orientation 6 rotates the image clockwise, so y=350 is valid only after rotation.
    art = Image.new("RGBA", (400, 240))
    ImageDraw.Draw(art).rectangle((300, 60, 390, 140), fill=(255, 10, 0, 255))
    art.getexif()[274] = 6
    original = art.tobytes()
    data = enka_build()

    def sample(**crop):
        options = CharacterOptions(artwork=art, template=template, **crop)
        image = render(data, artwork={}, options=options)
        return image.getpixel(target)

    red, green, blue = sample(center=(140, 350))
    assert red > 200 and max(green, blue) < 50
    assert sample(focus=Focus(x=140 / 240, y=350 / 400, zoom=0.58)) == (
        red,
        green,
        blue,
    )
    assert sample(center=(10, 20))[0] < 120
    assert sample()[0] > 200  # Default center ignores transparent margins.
    assert art.mode == "RGBA" and art.size == (400, 240)
    assert art.getexif()[274] == 6
    assert art.tobytes() == original


def test_invalid_crops_are_rejected():
    art = Image.new("RGB", (40, 24))
    art.getexif()[274] = 6
    for values in (
        {"center": (0, 0)},
        {"artwork": art, "center": (-1, 2)},
        {"artwork": art, "center": (0, float("nan"))},
        {"artwork": art, "center": (0, 0), "focus": Focus()},
        {"artwork": Image.new("RGB", (0, 10))},
    ):
        with pytest.raises(ValidationError):
            CharacterOptions(**values)
    with pytest.raises(ValueError, match="center"):
        render(
            enka_build(),
            artwork={},
            options=CharacterOptions(artwork=art, center=(30, 20)),
        )
