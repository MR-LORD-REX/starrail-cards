"""Drawing primitives shared by the card layouts. Coordinates are in design pixels."""

from __future__ import annotations

import math
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import overload

from PIL import Image, ImageDraw, ImageFont, ImageOps

from ..assets_manager import ArtSource, Artwork, open_image
from ..fonts import draw_runs, font_runs, text_font

PATH_NAMES = {
    "Warrior": "Destruction",
    "Rogue": "The Hunt",
    "Mage": "Erudition",
    "Shaman": "Harmony",
    "Warlock": "Nihility",
    "Knight": "Preservation",
    "Priest": "Abundance",
    "Memory": "Remembrance",
    "Elation": "Elation",
}
SCALE = 2
INK = (16, 16, 33)
WHITE = (255, 254, 251)
SILVER = (223, 226, 239)
GOLD = (255, 221, 157)
RULE = (248, 224, 192, 96)
RESAMPLE = Image.Resampling.LANCZOS
Color = tuple[int, ...]
Point = tuple[float, float]
Box = tuple[float, float, float, float]


def px(value: float) -> int:
    return round(value * SCALE)


@overload
def coords(values: tuple[float, float]) -> tuple[int, int]: ...


@overload
def coords(values: tuple[float, float, float, float]) -> tuple[int, int, int, int]: ...


@overload
def coords(values: tuple[float, ...]) -> tuple[int, ...]: ...


def coords(values: tuple[float, ...]) -> tuple[int, ...]:
    return tuple(map(px, values))


def mix(a: Color, b: Color, amount: float) -> Color:
    return tuple(round(x + (y - x) * amount) for x, y in zip(a, b))


def ramp(
    size: tuple[int, int], stops: list[tuple[float, int]], *, horizontal=False
) -> Image.Image:
    """Interpolate a one-dimensional alpha mask with arbitrary color stops."""
    length = size[0] if horizontal else size[1]
    strip = Image.new("L", (length, 1) if horizontal else (1, length))
    values: list[int] = []
    for (start, a), (end, b) in pairwise(stops):
        n = round(end * length) - round(start * length)
        values.extend(round(a + (b - a) * i / n) for i in range(n))
    strip.putdata(values)
    return strip.resize(size, Image.Resampling.NEAREST)


def font(size: float, face: str = "bold") -> ImageFont.FreeTypeFont:
    return text_font(px(size), face)


def width(text: str, size: float, face: str = "bold", tracking: float = 0) -> float:
    runs = list(font_runs(text, font(size, face), tracking))
    return (
        sum(f.getlength(part) / SCALE for part, f in runs)
        + max(0, len(runs) - 1) * tracking
    )


def fit_size(text: str, size: float, limit: float, face: str = "bold") -> float:
    return min(size, math.floor(size * limit / max(1, width(text, size, face)) * 2) / 2)


def title_breaks(text: str) -> list[tuple[str, str]]:
    """Prefer complete words, or punctuation boundaries in unspaced CJK text."""
    words = text.split()
    if len(words) > 1:
        return [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    return [
        (text[:i], text[i:])
        for i in range(len(text) - 1, 0, -1)
        if text[i - 1] in "！？，、。；："
        and text[i] not in "！？，、。；：」』】）"
    ]


def split_title(text: str, limit: float, size: int) -> tuple[list[str], float]:
    """Wrap a cone title at the most balanced word break, preserving its full name."""
    choices = title_breaks(text)
    if width(text, size) <= limit or not choices:
        return [text], fit_size(text, size, limit)
    lines = min(choices, key=lambda pair: max(width(line, size) for line in pair))
    return list(lines), min(fit_size(line, size, limit) for line in lines)


def icon(path: ArtSource, side: int, tint: Color | None = None) -> Image.Image:
    if isinstance(path, Path):
        return _packaged_icon(path, side, tint).copy()
    return _icon(path, side, tint)


@lru_cache(maxsize=192)
def _packaged_icon(path: Path, side: int, tint: Color | None) -> Image.Image:
    return _icon(path, side, tint)


def _icon(path: ArtSource, side: int, tint: Color | None) -> Image.Image:
    image: Image.Image | None
    if not isinstance(path, bytes) and path.name == "IconDefence.webp":
        # The supplied DEF icon is only 26 px. Trace the shield at 8x resolution.
        image = Image.new("RGBA", (128, 152))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((0, 0, 127, 72), 22, "white")
        draw.polygon(
            [
                (0, 32),
                (127, 32),
                (125, 69),
                (117, 94),
                (100, 119),
                (68, 150),
                (60, 150),
                (27, 119),
                (10, 94),
                (2, 69),
            ],
            "white",
        )
        draw.polygon(
            [(26, 21), (58, 21), (58, 118), (41, 101), (25, 72), (22, 52), (22, 25)],
            (0, 0, 0, 0),
        )
    else:
        image = open_image(path)
        if image is None:
            return Image.new("RGBA", (1, 1))
    bounds = image.getchannel("A").point(lambda a: 255 if a > 10 else 0).getbbox()
    if bounds:
        image = image.crop(bounds)
    image = ImageOps.contain(image, (side, side), RESAMPLE)
    if tint:
        tinted = Image.new("RGBA", image.size, tint[:3])
        tinted.putalpha(image.getchannel("A"))
        return tinted
    return image


class Canvas:
    def __init__(self, image: Image.Image, artwork: Artwork | None = None):
        self.artwork = artwork or {}
        self.im = image
        self.draw = ImageDraw.Draw(image, "RGBA")

    def line(self, box: Box, color: Color = RULE, thickness: float = 1) -> None:
        self.draw.line(coords(box), color, width=max(1, px(thickness)))

    def disc(
        self,
        x: float,
        y: float,
        r: float,
        fill: Color | None,
        outline: Color | None = None,
        thickness: float = 1,
    ) -> None:
        self.draw.ellipse(
            coords((x - r, y - r, x + r, y + r)), fill, outline, width=px(thickness)
        )

    def rect(
        self, box: Box, color: Color, radius: float = 0, outline: Color | None = None
    ):
        self.draw.rounded_rectangle(
            coords(box), radius=px(radius), fill=color, outline=outline, width=px(1)
        )

    def polygon(self, points: list[Point], fill: Color) -> None:
        self.draw.polygon([coords(p) for p in points], fill)

    def diamond(self, x: float, y: float, r: float, color: Color = GOLD) -> None:
        self.polygon([(x - r, y), (x, y - r), (x + r, y), (x, y + r)], color)

    def spark(
        self, x: float, y: float, r: float, color: Color = GOLD, ratio: float = 1
    ):
        points = []
        for i in range(8):
            a = math.pi / 4 * i
            d = r if i % 2 == 0 else r * 0.31
            points.append((x + d * math.cos(a) * ratio, y + d * math.sin(a)))
        self.polygon(points, color)

    def put(self, image: Image.Image, x: float, y: float, opacity: float = 1) -> None:
        alpha = image.getchannel("A")
        if opacity < 1:
            alpha = alpha.point(lambda i: round(i * opacity))
        self.im.paste(
            image, (px(x) - image.width // 2, px(y) - image.height // 2), alpha
        )

    def sprite(
        self,
        path: ArtSource | None,
        x: float,
        y: float,
        side: float,
        *,
        tint: Color | None = None,
        opacity: float = 1,
    ) -> None:
        if path is not None:
            self.put(icon(path, px(side), tint), x, y, opacity)

    def text(
        self,
        x: float,
        y: float,
        text: str,
        size: float,
        color: Color = WHITE,
        *,
        face: str = "bold",
        anchor: str = "l",
        limit: float | None = None,
        tracking: float = 0,
        shadow: bool = False,
        stroke: float = 0,
    ) -> float:
        """Align the capital letters and digits on a shared optical centre line."""
        if limit:
            if tracking:
                # Preserve the type size first, then fit the lettering itself.
                spare = max(0, limit - width(text, size, face))
                tracking = min(tracking, spare / max(1, len(text) - 1))
            size = max(1, fit_size(text, size, limit, face))
        base = font(size, face)
        y -= base.getbbox("H", anchor="ls")[1] / (2 * SCALE)
        length = width(text, size, face, tracking)
        x -= length * {"l": 0, "m": 0.5, "r": 1}[anchor]
        for part, f in draw_runs(text, base, tracking):
            if shadow:
                self.draw.text(
                    coords((x + 1, y + 2)),
                    part,
                    (8, 8, 18, 160),
                    font=f,
                    anchor="ls",
                    stroke_width=px(1 + stroke),
                )
            self.draw.text(
                coords((x, y)),
                part,
                color,
                font=f,
                anchor="ls",
                stroke_width=px(stroke),
            )
            x += f.getlength(part) / SCALE + tracking
        return length

    def heading(self, x: float, y: float, span: float, title: str) -> None:
        length = self.text(x + span / 2, y, title, 21, GOLD, anchor="m", tracking=3, limit=span - 52)
        for start, end in [
            (x, x + (span - length) / 2 - 17),
            (x + span, x + (span + length) / 2 + 17),
        ]:
            self.line((start, y, end, y))
            self.diamond(end, y, 3.5)
