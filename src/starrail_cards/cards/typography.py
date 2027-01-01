"""Profile copy with fallbacks for user names and signatures."""

from __future__ import annotations

import unicodedata

from ..fonts import continues_cluster, draw_runs
from .utils import (
    SCALE,
    WHITE,
    Canvas,
    Color,
    coords,
    font,
    px,
    title_breaks,
    width,
)


def clean_text(text: str, *, multiline: bool = False) -> str:
    value = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    value = "".join(
        ch
        for ch in value
        if ch in "\n\t" or unicodedata.category(ch) not in {"Cc", "Cs"}
    )
    if multiline:
        return "\n".join(" ".join(line.split()) for line in value.split("\n")).strip()
    return " ".join(value.split())


def measure(
    text: str, size: float, style: str = "regular", tracking: float = 0
) -> float:
    return width(text, size, style, tracking)


def _prefix(
    text: str,
    width: float,
    size: float,
    style: str,
    tracking: float = 0,
    tail: str = "",
) -> int:
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if measure(text[:middle] + tail, size, style, tracking) <= width:
            low = middle
        else:
            high = middle - 1
    while 0 < low < len(text) and continues_cluster(text, low):
        low -= 1
    return low


def shorten(
    text: str, width: float, size: float, style: str, tracking: float = 0
) -> str:
    if measure(text, size, style, tracking) <= width:
        return text
    if measure("…", size, style, tracking) > width:
        return ""
    end = _prefix(text, width, size, style, tracking, tail="…")
    return text[:end].rstrip(" …") + "…"


def wrap(text: str, width: float, size: float, style: str, max_lines: int) -> list[str]:
    """Respect explicit lines and allow long unbroken words to wrap."""
    lines: list[str] = []
    paragraphs = [paragraph for paragraph in text.split("\n") if paragraph]
    for i, paragraph in enumerate(paragraphs):
        remaining = paragraph
        while remaining and len(lines) < max_lines:
            if len(lines) == max_lines - 1:
                if i < len(paragraphs) - 1:
                    remaining = remaining.rstrip(" …") + "…"
                lines.append(shorten(remaining, width, size, style))
                return lines
            if measure(remaining, size, style) <= width:
                lines.append(remaining)
                break
            end = max(1, _prefix(remaining, width, size, style))
            while end < len(remaining) and continues_cluster(remaining, end):
                end += 1
            space = remaining.rfind(" ", 0, end + 1)
            if space > 0:
                end = space
            lines.append(remaining[:end])
            remaining = remaining[end:].lstrip()
    return lines


def fit_two_lines(
    text: str,
    width: float,
    size: float,
    min_size: float,
    style: str,
) -> tuple[list[str], float]:
    """Fit a short label, using a balanced break at a word boundary when possible."""
    pairs = title_breaks(text)
    # A long unbroken word or a language without spaces can still wrap by glyph.
    trial = size
    while True:
        if measure(text, trial, style) <= width:
            return [text], trial
        if pairs:
            pair = min(
                pairs, key=lambda p: max(measure(line, trial, style) for line in p)
            )
            if max(measure(line, trial, style) for line in pair) <= width:
                return list(pair), trial
        else:
            lines = wrap(text, width, trial, style, 2)
            if "".join(lines) == text:
                return lines, trial
        if trial == min_size:
            return wrap(text, width, trial, style, 2), trial
        trial = max(min_size, trial - 1)


class ProfileCanvas(Canvas):
    def label(
        self,
        x: float,
        y: float,
        text: str,
        size: float,
        color: Color = WHITE,
        *,
        face: str = "regular",
        anchor: str = "l",
        tracking: float = 0,
        limit: float | None = None,
        min_size: float | None = None,
        shadow: bool = False,
    ) -> float:
        if limit is not None:
            minimum = min_size if min_size is not None else size
            while size > minimum and measure(text, size, face, tracking) > limit:
                size = max(minimum, size - 1)
            text = shorten(text, limit, size, face, tracking)
        length = measure(text, size, face, tracking)
        x -= length * {"l": 0, "m": 0.5, "r": 1}[anchor]
        base = font(size, face)
        y -= base.getbbox("H", anchor="ls")[1] / (2 * SCALE)
        for part, run_font in draw_runs(text, base, tracking):
            if shadow:
                self.draw.text(
                    coords((x, y + 1.8)),
                    part,
                    (6, 8, 19, 172),
                    font=run_font,
                    anchor="ls",
                    stroke_width=px(0.65),
                )
            self.draw.text(coords((x, y)), part, color, font=run_font, anchor="ls")
            x += run_font.getlength(part) / SCALE + tracking
        return length
