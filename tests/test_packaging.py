"""Check distribution resources without building or installing during pytest."""

import subprocess
import sys
import tomllib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from hoyo import Language
from PIL import Image, ImageChops
from test_personal import _notes

import starrail_cards
from starrail_cards.assets_manager import open_image
from starrail_cards.cards.art import ELEMENTS
from starrail_cards.cards.banners.utils import PATHS
from starrail_cards.cards.calendar_modes import MODES
from starrail_cards.cards.utils import PATH_NAMES

PACKAGE = Path(starrail_cards.__file__).parent


def test_packaged_sprites_have_portable_names_and_decode():
    # Compare names, not Path.exists(), to catch Linux failures on Windows.
    assets = PACKAGE / "assets"
    sprites = {
        path.relative_to(assets).as_posix(): path
        for path in assets.rglob("*")
        if path.suffix in {".png", ".webp", ".jpg"}
    }
    assert len(sprites) == len({name.casefold() for name in sprites})
    assert ELEMENTS["Thunder"][0] == "lightning"
    assert dict(PATHS.values()) == {
        key.lower(): name for key, name in PATH_NAMES.items()
    }
    expected = {
        "extra/TP.png",
        "enka_profile/video/hsr_bg.jpg",
        *(f"paths/{name.lower()}.webp" for name in PATH_NAMES),
        *(f"elements/{name}.png" for name, _ in ELEMENTS.values()),
        *(f"modes/{mode.icon}.png" for mode in MODES.values()),
    }
    assert expected <= sprites.keys()
    for name, path in sprites.items():
        assert open_image(path) is not None, name


def test_read_only_package_matches_normal_render(tmp_path):
    # A zip import exercises importlib.resources without a writable package tree
    # or filesystem paths for fonts. Use the data globs from the actual build.
    config = Path(__file__).resolve().parents[1] / "pyproject.toml"
    settings = tomllib.loads(config.read_text(encoding="utf-8"))["tool"]["setuptools"]
    patterns = settings["package-data"]["starrail_cards"]
    declared = {path for pattern in patterns for path in PACKAGE.glob(pattern)}
    resources = {
        path
        for path in PACKAGE.rglob("*")
        if path.is_file() and path.suffix not in {".py", ".pyc"}
    }
    assert declared == resources
    assert PACKAGE / "py.typed" in declared
    archive = tmp_path / "cards.zip"
    with ZipFile(archive, "w") as bundle:
        for path in [*PACKAGE.rglob("*.py"), *declared]:
            bundle.write(path, path.relative_to(PACKAGE.parent).as_posix())

    data = _notes()
    data.meta.language = Language.FRENCH
    script = """
import sys
import zipfile
sys.path.insert(0, sys.argv[1])
from hoyo.games.hsr.models.notes import Notes
from starrail_cards import render
from starrail_cards.assets_manager import ASSETS

assert isinstance(ASSETS, zipfile.Path)
with render(Notes.model_validate_json(sys.stdin.buffer.read())) as image:
    image.save(sys.stdout.buffer, "PNG")
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", script, str(archive)],
        cwd=tmp_path,
        input=data.model_dump_json(round_trip=True, exclude_unset=True).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    assert list(tmp_path.iterdir()) == [archive]
    with (
        Image.open(BytesIO(result.stdout)) as actual,
        starrail_cards.render(data) as expected,
    ):
        assert actual.mode == expected.mode == "RGB"
        assert actual.size == expected.size
        assert ImageChops.difference(actual, expected).getbbox() is None
