"""Bundled regional fonts with thread-local FreeType handles."""

from __future__ import annotations

import threading
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import regex  # type: ignore[import-untyped]
from hoyo import Language
from PIL import ImageFont

from .assets_manager import ASSETS, _resource_bytes

_LANGUAGE: ContextVar[str | None] = ContextVar("card_language", default=None)
_CJK_INDEX = {"ja": 0, "ko": 1, "zh-cn": 2, "zh-tw": 3}
_ENGLISH = {
    "bold": "DIN-Bold.ttf",
    "regular": "DIN-Regular.ttf",
    "title": "InstrumentSerif-Regular.ttf",
}
_CLUSTERS = regex.compile(r"\X")


def current_language() -> str:
    """Return the active SDK locale, defaulting to English."""
    return _LANGUAGE.get() or "en"


def language_is_set() -> bool:
    """Return whether a render has selected its language."""
    return _LANGUAGE.get() is not None


@contextmanager
def font_language(language: Language | str) -> Iterator[None]:
    """Scope translations and typography to one render.

    Args:
        language: An SDK language or an accepted locale string.

    Yields:
        Control with the selected language active until context exit.
    """
    token = _LANGUAGE.set(Language.parse(language).value)
    try:
        yield
    finally:
        _LANGUAGE.reset(token)


@lru_cache(maxsize=48)
def _faces(language: str, style: str) -> tuple[str, ...]:
    family = "NotoSerif" if style == "title" else "NotoSans"
    weight = "Bold" if style == "bold" else "Regular"
    latin = f"{family}-{weight}.ttf"
    thai = f"{family}Thai-{weight}.ttf"
    cjk = f"{family}CJK-{weight}.ttc"
    # Keep a Latin cap height for Thai. A whole Thai run uses the Thai face.
    if language in _CJK_INDEX:
        return cjk, latin, thai
    if language == "en":
        return _ENGLISH[style], latin, thai, cjk
    return latin, thai, cjk


class _CardFont(ImageFont.FreeTypeFont):
    """Track the source file separately from Pillow's platform-dependent path."""

    _card_source: str


def _load(name: str, size: int, index: int, probe: bool = False) -> ImageFont.FreeTypeFont:
    path = ASSETS / "fonts" / name
    layout = ImageFont.Layout.BASIC if probe else None
    # File-backed collections avoid copying a whole TTC for every point size.
    source = str(path) if isinstance(path, Path) else BytesIO(_resource_bytes(path))
    face = _CardFont(source, max(size, 1), index=index, layout_engine=layout)
    face._card_source = name
    return face


class _WorkerFonts(threading.local):
    def __init__(self) -> None:
        # FreeType faces have mutable glyph buffers. Never use one in two threads.
        self.load = lru_cache(maxsize=64)(_load)


_worker = _WorkerFonts()


def _font(name: str, size: int, language: str, *, probe: bool = False) -> ImageFont.FreeTypeFont:
    index = _CJK_INDEX.get(language, 0) if name.endswith(".ttc") else 0
    return _worker.load(name, size, index, probe)


def text_font(size: int, face: str, *, original: bool = False) -> ImageFont.FreeTypeFont:
    """Choose a packaged font at device resolution.

    Args:
        size: Size in pixels.
        face: One of bold, regular or title.
        original: Keep the English face, for instance for the watermark.

    Returns:
        A worker-local font using the correct regional face.
    """
    language = current_language()
    name = _ENGLISH[face] if original else _faces(language, face)[0]
    return _font(name, size, language)


@lru_cache(maxsize=16384)
def _supports(name: str, language: str, character: str) -> bool:
    face = _font(name, 36, language, probe=True)
    glyph = face.getmask(character)
    missing = face.getmask("\U0010ffff")
    return glyph.size != missing.size or bytes(glyph) != bytes(missing)


def continues_cluster(text: str, index: int) -> bool:
    """Check whether a potential break falls within a grapheme cluster.

    Args:
        text: The label being wrapped.
        index: Position of the character after the break.

    Returns:
        True if the previous and current characters must stay together.
    """
    if index <= 0 or index >= len(text) or text.isascii():
        return False
    return any(m.start() < index < m.end() for m in _CLUSTERS.finditer(text))


def font_runs(
    text: str, base: ImageFont.FreeTypeFont, tracking: float = 0
) -> Iterator[tuple[str, ImageFont.FreeTypeFont]]:
    """Group grapheme clusters for identical measuring and drawing.

    Args:
        text: UI label, player text or a translated provider field.
        base: Starting font for the selected locale.
        tracking: Additional space between graphemes in design pixels.

    Yields:
        Text and its corresponding font, one cluster at a time for tracking.
    """
    if not text:
        return
    if text.isascii():
        for part in text if tracking else (text,):
            yield part, base
        return
    language = current_language()
    name = base._card_source if isinstance(base, _CardFont) else _faces(language, "regular")[0]
    style = "title" if "Serif" in name else "bold" if "Bold" in name else "regular"
    text = unicodedata.normalize("NFC", text)
    active = base
    start = 0
    for match in _CLUSTERS.finditer(text):
        character = match[0][0]
        face = base
        if not character.isascii() and not character.isspace() and not _supports(name, language, character):
            for fallback in _faces(language, style):
                if _supports(fallback, language, character):
                    face = _font(fallback, round(base.size), language)
                    break
        if match.start() and (tracking or active is not face):
            yield text[start:match.start()], active
            start = match.start()
        active = face
    yield text[start:], active


draw_runs = font_runs
