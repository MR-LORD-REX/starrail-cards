"""Checkout-only checks for the documentation, using synthetic SDK data."""

import inspect
import re
import runpy
import sys
from contextlib import closing
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock

import hsr_opt
import pytest
from character_fixtures import benchmark_for, enka_build, owner_build
from hoyo import EnkaHSRClient, HSRClient, Mode
from hoyo.games.hsr.models.calendar import EndgameSchedules, Events
from hoyo.games.hsr.models.endgame import AnomalyRecords
from PIL import Image
from test_battle import META, scheduled
from test_calendar import _activity, _banners, _response, _rotation
from test_clients import UID, _wars
from test_personal import _achievements, _exploration, _notes
from test_profile import _overview, _roster, _showcase

from starrail_cards import (
    AssetManager,
    EnkaCards,
    HoyolabCards,
    ScheduleOptions,
    render,
)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EXAMPLES = DOCS / "examples"
METHODS = [
    (provider, name)
    for provider, client in (("enka", EnkaCards), ("hoyolab", HoyolabCards))
    for name, _ in inspect.getmembers(client, inspect.iscoroutinefunction)
    if name.endswith("_card")
]


@pytest.fixture
def gallery(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT))
    import main

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(main, "OUTPUT", tmp_path / "examples")
    monkeypatch.setenv("HOYO_LTOKEN_V2", "example-token")
    monkeypatch.setenv("HOYO_LTUID_V2", "test-account")
    monkeypatch.setenv("HSR_GAME_UID", UID)
    for key in ("TOKEN_2", "LTUID_2", "UID_2"):
        monkeypatch.delenv(key, raising=False)
    return main


@pytest.fixture
def providers(gallery, monkeypatch):
    # Keep the real clients, options, layout pipeline and encoding. Replace the
    # network entry points, including the optional optimizer, in the SDKs.
    showcase, roster = _showcase(), _roster()
    showcase.characters[0].id = roster.characters[0].id = 1003
    anomaly = AnomalyRecords.model_validate(
        {
            "meta": META,
            "records": [],
            "role": {"uid": UID, "nickname": "Example", "server": "test"},
        }
    )
    for client, responses in (
        (EnkaHSRClient, {"profile": showcase, "character": enka_build()}),
        (
            HSRClient,
            {
                "characters": roster,
                "character": owner_build(),
                "info": _overview(),
                "banners": _banners(),
                "events": _response(Events, events=[_activity(current_progress=3)]),
                "endgames": _response(
                    EndgameSchedules, schedules=[_rotation(current_progress=10)]
                ),
                "moc": scheduled(Mode.MOC),
                "pf": scheduled(Mode.PURE_FICTION),
                "shadow": scheduled(Mode.SHADOW),
                "anomaly": anomaly,
                "cw": _wars(),
                "notes": _notes(),
                "achievements": _achievements(),
                "exploration": _exploration(),
            },
        ),
    ):
        for name, data in responses.items():
            monkeypatch.setattr(client, f"fetch_{name}", AsyncMock(return_value=data))
    score = AsyncMock(side_effect=lambda data, **kwargs: benchmark_for(data))
    monkeypatch.setattr(hsr_opt.Client, "benchmark", score)
    monkeypatch.setattr(gallery, "build_eligibility_issue", lambda _: None)
    monkeypatch.setattr(AssetManager, "prepare", AsyncMock(return_value={}))
    monkeypatch.setattr("builtins.input", lambda prompt: UID)
    return score


def test_gallery_uses_separate_accounts_only_when_configured(gallery, monkeypatch):
    general, owner = gallery.accounts()
    assert general is owner and owner.game_uid == UID
    monkeypatch.setenv("TOKEN_2", "second-token")
    with pytest.raises(KeyError):
        gallery.accounts()
    monkeypatch.setenv("LTUID_2", "second-account")
    monkeypatch.setenv("UID_2", "800000002")
    general, owner = gallery.accounts()
    assert general.game_uid == "800000002"
    assert owner.game_uid == UID


@pytest.mark.parametrize("source", [_showcase, _roster, _overview])
def test_masking_preserves_original_sdk_objects(gallery, source):
    original = source()
    snapshot = original.model_copy(deep=True)
    masked = gallery.example_profile(original)
    assert masked.uid == str(masked.player.uid) == gallery.EXAMPLE_UID
    assert masked.player.nickname == "Trailblazer"
    if source is _showcase:
        assert not masked.player.signature and masked.player.birthday is None
        assert masked.player.personal_card_id is None
    assert original == snapshot


def test_full_gallery_and_score_reuse(gallery, providers, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py"])
    gallery.main()
    assert providers.await_count == 2
    assert {call.args[0].meta.provider for call in providers.await_args_list} == {
        "enka",
        "hoyolab",
    }
    expected = {p.name for p in EXAMPLES.glob("*.jpg")}
    assert len(expected) == 26
    assert {p.name for p in gallery.OUTPUT.iterdir()} == expected
    for folder in (EXAMPLES, gallery.OUTPUT):
        for name in expected:
            path = folder / name
            assert path.stat().st_size < 1_048_576
            with Image.open(path) as image:
                image.load()
                assert image.format == "JPEG" and image.mode == "RGB"
                assert not image.getexif() and "comment" not in image.info
                if "-character" in name:
                    portrait, scored = "portrait" in name, "benchmark" in name
                    if portrait:
                        assert image.size == (1080, 1400 if scored else 1280)
                    else:
                        assert image.size == (2020 if scored else 1920, 800)

    # Changing only player identity must leave every exported JPEG identical,
    # including character benchmarks and the role embedded in Anomaly records.
    baseline = {name: (gallery.OUTPUT / name).read_bytes() for name in expected}
    for key, fetch in (
        ("events", HSRClient.fetch_events),
        ("endgame", HSRClient.fetch_endgames),
    ):
        for personal in (False, True):
            suffix = "-personal" if personal else ""
            options = ScheduleOptions(personal=personal)
            with closing(render(fetch.return_value, options=options)) as expected_image:
                assert baseline[f"hoyolab-{key}{suffix}.jpg"] == gallery.jpeg(
                    expected_image
                )

    new_uid = "800000003"
    monkeypatch.setenv("HSR_GAME_UID", new_uid)
    for fetch in (
        EnkaHSRClient.fetch_profile,
        EnkaHSRClient.fetch_character,
        HSRClient.fetch_characters,
        HSRClient.fetch_character,
        HSRClient.fetch_info,
    ):
        record = fetch.return_value
        record.uid = new_uid
        record.player.uid = type(record.player.uid)(new_uid)
        record.player.nickname = "Other player"
    player = EnkaHSRClient.fetch_profile.return_value.player
    player.signature = "Private message"
    player.birthday = 101
    role = HSRClient.fetch_anomaly.return_value.role
    role.uid, role.nickname = new_uid, "Another nickname"
    gallery.main()
    for name, original in baseline.items():
        assert (gallery.OUTPUT / name).read_bytes() == original, name


@pytest.mark.parametrize("key", ["events", "endgame"])
def test_personal_examples_are_distinct_from_the_public_view(key):
    shared = EXAMPLES / f"hoyolab-{key}.jpg"
    private = EXAMPLES / f"hoyolab-{key}-personal.jpg"
    assert shared.read_bytes() != private.read_bytes()


def test_jpeg_encoder_reduces_quality_before_dimensions(gallery, monkeypatch):
    with Image.effect_noise((320, 200), 64).convert("RGB") as image:
        first = gallery.jpeg(image)
        monkeypatch.setattr(gallery, "MAX_BYTES", len(first))
        encoded = gallery.jpeg(image)
        assert len(encoded) < len(first)
        with Image.open(BytesIO(encoded)) as decoded:
            assert decoded.size == image.size


def test_gallery_and_method_pages_link_every_image():
    actual = {p.name for p in EXAMPLES.glob("*.jpg")}
    gallery = (EXAMPLES / "index.md").read_text(encoding="utf-8")
    pattern = r"!\[[^\]]+\]\((?:\.\./\.\./examples/)?([\w-]+\.jpg)\)"
    assert sorted(re.findall(pattern, gallery)) == sorted(actual)
    images = []
    for provider, method in METHODS:
        page = DOCS / "clients" / provider / f"{method}.md"
        images.extend(re.findall(pattern, page.read_text(encoding="utf-8")))
        assert f"../clients/{provider}/{method}.md" in gallery
    assert sorted(images) == sorted(actual)


def test_retry_windows_sharing_violation(gallery, monkeypatch, tmp_path):
    source, dest = tmp_path / "source", tmp_path / "dest"
    source.write_bytes(b"new")
    replace = Path.replace
    blocked = PermissionError("locked")
    blocked.winerror = 32
    attempts = []

    def transient(path, target):
        attempts.append(path)
        if len(attempts) == 1:
            raise blocked
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", transient)
    monkeypatch.setattr(gallery.time, "sleep", lambda delay: None)
    gallery._replace(source, dest)
    assert attempts == [source, source]
    assert dest.read_bytes() == b"new"


def test_failed_update_restores_old_gallery(gallery, tmp_path, monkeypatch):
    staged, output = tmp_path / "staged", tmp_path / "output"
    staged.mkdir()
    output.mkdir()
    (output / "a.jpg").write_bytes(b"old")
    (output / "index.md").write_bytes(b"gallery")
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        (staged / name).write_bytes(b"new")

    def fail_last(source, target):
        if source.name == "c.jpg":
            raise PermissionError()
        source.replace(target)

    monkeypatch.setattr(gallery, "_replace", fail_last)
    with pytest.raises(PermissionError):
        gallery.update_gallery(staged, output)
    assert {p.name: p.read_bytes() for p in output.iterdir()} == {
        "a.jpg": b"old",
        "index.md": b"gallery",
    }


def test_failed_request_keeps_previous_files_and_hides_error(gallery, monkeypatch):
    gallery.OUTPUT.mkdir()
    old = gallery.OUTPUT / "old.jpg"
    old.write_bytes(b"original")

    async def fail(folder, *, benchmarks):
        assert not benchmarks
        (folder / "new.jpg").write_bytes(b"new")
        raise ValueError("private provider response")

    monkeypatch.setattr(gallery, "render_examples", fail)
    monkeypatch.setattr(sys, "argv", ["main.py", "--skip-benchmarks"])
    with pytest.raises(SystemExit) as exc:
        gallery.main()
    assert "private" not in str(exc.value)
    assert list(gallery.OUTPUT.iterdir()) == [old]
    assert old.read_bytes() == b"original"


@pytest.mark.parametrize("provider,method", METHODS)
def test_documented_method_runs_offline(provider, method, providers, tmp_path):
    page = DOCS / "clients" / provider / f"{method}.md"
    text = page.read_text(encoding="utf-8")
    (source,) = re.findall(r"```python\n(.*?)```", text, re.DOTALL)
    assert f"await cards.{method}(" in source
    script = tmp_path / "example.py"
    script.write_text(source, encoding="utf-8")
    runpy.run_path(str(script), run_name="__main__")
    name = f"{provider}-{method.removesuffix('_card')}"
    with Image.open(tmp_path / f"{name}.png") as image:
        assert image.mode == "RGB"
        image.verify()
    assert f"../../examples/{name}.jpg" in text
    providers.assert_not_awaited()


@pytest.mark.parametrize(
    "page",
    [
        ROOT / "README.md",
        *sorted((DOCS / "getting-started").glob("*.md")),
        *sorted((DOCS / "guides").glob("*.md")),
        *sorted((DOCS / "models").glob("*.md")),
    ],
    ids=lambda path: (
        path.stem if path.parent == ROOT else f"{path.parent.name}-{path.stem}"
    ),
)
def test_guide_examples_use_public_imports_and_synthetic_data(
    page, providers, tmp_path
):
    blocks = re.findall(
        r"```python\n(.*?)```", page.read_text(encoding="utf-8"), re.DOTALL
    )
    for i, source in enumerate(blocks):
        script = tmp_path / f"example_{i}.py"
        script.write_text(source, encoding="utf-8")
        runpy.run_path(str(script), run_name="__main__")
    providers.assert_not_awaited()
