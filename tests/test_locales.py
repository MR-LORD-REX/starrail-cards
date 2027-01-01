"""Offline checks for packaged translations and the fonts used to draw them."""

import ast
import asyncio
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from string import Formatter
from types import SimpleNamespace

import pytest
from fontTools.ttLib import TTFont
from hoyo import Language
from hoyo.core.errors import ConfigurationError
from PIL import Image

from starrail_cards import cards
from starrail_cards.assets_manager import ASSETS
from starrail_cards.cards.art import ELEMENTS
from starrail_cards.cards.calendar_modes import MODES, UNKNOWN
from starrail_cards.cards.character import _benchmark, _equipment
from starrail_cards.cards.typography import ProfileCanvas, fit_two_lines, measure, wrap
from starrail_cards.cards.utils import (
    PATH_NAMES,
    SCALE,
    Canvas,
    font,
    split_title,
    width,
)
from starrail_cards.fonts import (
    current_language,
    font_language,
    font_runs,
    language_is_set,
    text_font,
)
from starrail_cards.i18n import (
    LOCALE,
    MONTHS,
    catalog,
    date_text,
    duration_text,
    localized,
    tr,
)


def _fields(template):
    return Counter(
        (key, spec, conversion)
        for _, key, spec, conversion in Formatter().parse(template)
        if key is not None
    )


def test_packaged_catalogs_match_sdk_languages():
    names = {item.name for item in LOCALE.iterdir() if item.name.endswith(".json")}
    assert names == {f"{lang.value}.json" for lang in Language}
    english = catalog("en")
    assert english and english == {key: key for key in english}
    with pytest.raises(TypeError):
        english["Achievements"] = "Changed"


@pytest.mark.parametrize("lang", list(Language))
def test_catalog_keys_and_format_placeholders(lang):
    raw = (LOCALE / f"{lang.value}.json").read_text(encoding="utf-8")
    pairs = json.loads(raw, object_pairs_hook=list)
    assert len(pairs) == len(dict(pairs)), "duplicate translation key"
    translated = catalog(lang)
    assert translated.keys() == catalog("en").keys()
    for key, translation in translated.items():
        assert translation.strip() and "\ufffd" not in translation, key
        assert _fields(translation) == _fields(key), key


def test_renderer_messages_have_catalog_entries():
    keys = {
        *MONTHS,
        *PATH_NAMES.values(),
        *(mode.name for mode in MODES.values()),
        UNKNOWN.name,
        *_equipment.BASIC_STATS.values(),
        *_equipment.EXTRA_STATS.values(),
        *_equipment.SLOTS,
        *_benchmark.ACTION_NAMES.values(),
        *_benchmark.OUTPUT_NAMES.values(),
        *(f"{mode} BENCHMARK" for mode in _benchmark.MODES.values()),
        *(
            f"{name.upper()} DISTRIBUTION"
            for name in _benchmark.DISTRIBUTION_NAMES.values()
        ),
        "OUTPUT DISTRIBUTION",
    }
    for element, _ in ELEMENTS.values():
        keys.update((element.title(), f"{element.title()} DMG"))

    # Catch new literal tr() calls even when the corresponding card needs rare data.
    card_root = Path(cards.__file__).parent
    for path in (card_root.parent / "i18n.py", *card_root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            if node.func.id != "tr" or not node.args:
                continue
            key = node.args[0]
            if isinstance(key, ast.Constant):
                keys.add(key.value)
            elif isinstance(key, ast.IfExp):
                for branch in (key.body, key.orelse):
                    if isinstance(branch, ast.Constant):
                        keys.add(branch.value)
    assert not keys - catalog("en").keys()


def test_localized_dates_countdowns_and_fallback():
    with font_language("ja-jp"):
        assert date_text(date(2026, 7, 3)) == "2026年7月3日"
        assert date_text(date(2026, 7, 3), year=False) == "7月3日"
        assert duration_text(59) == "<1分"
        assert tr("Unknown label {n}", n=2) == "Unknown label 2"
    assert duration_text(90000) == "1d 01h"
    assert duration_text(3600.2, precise=True) == "1h 00m 01s"
    assert duration_text(-1, precise=True) == "0s"


def test_explicit_language_outer_scope_and_sdk_metadata():
    @localized
    def read(data, *, lang=None):
        return current_language(), tr("Achievements")

    metadata = {"meta": {"language": "ja"}}
    assert read(data=metadata) == ("ja", catalog("ja")["Achievements"])
    page = SimpleNamespace(
        roster=SimpleNamespace(meta=SimpleNamespace(language=Language.KOREAN))
    )
    assert read(page)[0] == "ko"
    assert read(SimpleNamespace(language="zh_tw"))[0] == "zh-tw"
    with font_language("fr"):
        assert read(page)[0] == "fr"
        assert read(page, lang="de-DE")[0] == "de"
        assert read(page, lang="en")[0] == "en"
        with pytest.raises(ConfigurationError):
            read(page, lang="unsupported")
        assert current_language() == "fr"
    assert read({}) == ("en", "Achievements")
    assert not language_is_set()


async def test_concurrent_render_tasks_and_worker_threads_keep_distinct_languages():
    def render():
        return current_language(), tr("Achievements"), font(20)

    @localized
    async def read(data, *, lang=None):
        await asyncio.sleep(0)
        return await asyncio.to_thread(render)

    results = await asyncio.gather(*(read({}, lang=lang) for lang in Language))
    for lang, (code, label, worker_font) in zip(Language, results, strict=True):
        assert (code, label) == (lang.value, catalog(lang)["Achievements"])
        with font_language(lang):
            assert worker_font is not font(20)
            assert worker_font.getname() == font(20).getname()
    assert current_language() == "en" and not language_is_set()


def test_packaged_font_coverage_for_all_translations():
    # Collect the actual fallback decisions. Read each face's character map once.
    required = defaultdict(set)
    for lang in Language:
        with font_language(lang):
            for style in ("regular", "bold", "title"):
                base = font(20, style)
                for template in catalog(lang).values():
                    text = template.format_map(defaultdict(int))
                    for part, face in font_runs(text, base):
                        required[face._card_source, face.index].update(part)

    fonts = ASSETS / "fonts"
    for (name, index), chars in required.items():
        with (
            (fonts / name).open("rb") as stream,
            TTFont(stream, fontNumber=index, lazy=True) as face,
        ):
            cmap = face.getBestCmap()
            missing = {c for c in chars if not c.isspace() and ord(c) not in cmap}
            assert not missing, (name, index, missing)
    for name in ("InstrumentSerif-OFL.txt", "Noto-OFL.txt", "NotoCJK-OFL.txt"):
        assert "OPEN FONT LICENSE" in (fonts / name).read_text(encoding="utf-8").upper()


@pytest.mark.parametrize(
    ("style", "name"),
    [
        ("regular", "DIN-Regular.ttf"),
        ("bold", "DIN-Bold.ttf"),
        ("title", "InstrumentSerif-Regular.ttf"),
    ],
)
def test_english_keeps_original_fonts_and_spacing(style, name):
    base = font(24, style)
    assert base._card_source == name
    text = "Café 123"
    assert list(font_runs(text, base)) == [(text, base)]
    assert width(text, 24, style) == base.getlength(text) / SCALE
    expected = sum(base.getlength(c) / SCALE for c in text) + 2 * (len(text) - 1)
    assert width(text, 24, style, 2) == expected


@pytest.mark.parametrize(
    ("lang", "region", "index"),
    [("ja", "JP", 0), ("ko", "KR", 1), ("zh-cn", "SC", 2), ("zh-tw", "TC", 3)],
)
def test_regional_cjk_faces_and_english_watermark(lang, region, index):
    with font_language(lang):
        for style, family in (
            ("regular", "Sans"),
            ("bold", "Sans"),
            ("title", "Serif"),
        ):
            ((part, face),) = font_runs("星", font(20, style))
            assert part == "星" and face.index == index
            assert face.getname()[0] == f"Noto {family} CJK {region}"
        assert text_font(14, "bold", original=True)._card_source == "DIN-Bold.ttf"


def test_japanese_line_breaks_and_thai_graphemes():
    with font_language("ja"):
        text = "ダンス！ダンス！ダンス！"
        for lines, size in (
            split_title(text, 242, 34),
            fit_two_lines(text, 187, 20, 16, "bold"),
        ):
            assert lines == ["ダンス！ダンス！", "ダンス！"]
            assert size >= 20
    with font_language("th"):
        runs = list(font_runs("นั้น", font(24), tracking=2))
        assert [part for part, _ in runs] == ["นั้", "น"]
        assert wrap("นั้น", 1, 24, "regular", 2)[0] == "นั้"


@pytest.mark.parametrize(
    ("lang", "text"),
    [("en", "E0 星 · Ёж"), ("th", "ระดับ 60"), ("vi", "Thành tựu 星")],
)
@pytest.mark.parametrize("tracking", [0, 1.5])
def test_measurement_and_drawing_agree_across_canvases(lang, text, tracking):
    with font_language(lang):
        base = font(20, "bold")
        runs = list(font_runs(text, base, tracking))
        assert "".join(part for part, _ in runs) == text
        if lang == "en":
            assert runs[-1][1]._card_source == "NotoSans-Bold.ttf"
        expected = sum(face.getlength(part) / SCALE for part, face in runs)
        expected += (len(runs) - 1) * tracking
        assert width(text, 20, "bold", tracking) == expected
        assert measure(text, 20, "bold", tracking) == expected
        first = Image.new("RGB", (500, 100))
        second = first.copy()
        assert Canvas(first).text(0, 25, text, 20, tracking=tracking) == expected
        assert (
            ProfileCanvas(second).label(0, 25, text, 20, face="bold", tracking=tracking)
            == expected
        )
        assert first.getbbox() is not None
        assert first.tobytes() == second.tobytes()
