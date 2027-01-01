"""Shared frame, insignia and progress marks for personal cards."""

from __future__ import annotations

from PIL import Image, ImageChops, ImageOps

from ...assets_manager import ArtSource
from ...i18n import tr
from ..art import (
    BLUE,
    GOLD,
    IVORY,
    MUTED,
    NAVY,
    STATIC,
    chamfer,
    clipped_mask,
    fade,
    open_image,
    trim_alpha,
)
from ..typography import ProfileCanvas
from ..utils import RESAMPLE, Color, coords, mix, px, ramp, width

WIDTH = 896
MARGIN = 28
PANEL = WIDTH - 2 * MARGIN
HEADER = 143
ICE = (155, 214, 255)
MINT = (136, 237, 214)
LILAC = (202, 186, 255)


def symbol(
    c: ProfileCanvas,
    path: ArtSource | None,
    x: float,
    y: float,
    side: int,
    color: Color,
    *,
    tint: bool = True,
) -> None:
    """Render the supplied emblem or a fallback star.

    Args:
        c: Destination canvas.
        path: Prepared image bytes or packaged artwork.
        x: Horizontal center of the emblem.
        y: Vertical center of the emblem.
        side: Maximum side length in design pixels.
        color: Tint and fallback star color.
        tint: Replace the original colors while preserving the alpha channel.
    """
    image = open_image(path)
    if image is None or not image.getbbox():
        c.spark(x, y, side * 0.40, color)
        c.spark(x, y, side * 0.21, NAVY)
        return
    icon = ImageOps.contain(trim_alpha(image), coords((side, side)), RESAMPLE)
    if tint:
        solid = Image.new("RGBA", icon.size, color)
        solid.putalpha(icon.getchannel("A"))
        icon = solid
    c.put(icon, x, y)


def _emblem(c: ProfileCanvas, mode: str, crest: ArtSource | None) -> None:
    x, y = 84, 74
    c.disc(x, y, 50, (*NAVY, 156), (*GOLD, 105))
    c.disc(x, y, 44, (*BLUE, 24), (*GOLD, 155))
    for start in (14, 194):
        c.draw.arc(
            coords((x - 50, y - 50, x + 50, y + 50)), start, start + 65, GOLD, px(2)
        )
    for sign in (-1, 1):
        c.diamond(x + 44 * sign, y, 4, GOLD)
    if crest:
        symbol(c, crest, x, y, 61, GOLD)
    elif mode == "achievements":
        symbol(c, STATIC / "img" / "achievements.png", x, y, 66, GOLD)
    elif mode == "notes":
        c.disc(x, y, 29, None, GOLD, 3)
        for sign in (-1, 1):
            c.line((x + sign * 21, y, x + sign * 25, y), GOLD, 2)
            c.line((x, y + sign * 21, x, y + sign * 25), GOLD, 2)
        c.line((x, y - 17, x, y), IVORY, 4)
        c.line((x, y, x + 14, y + 9), IVORY, 4)
        c.disc(x, y, 4, GOLD)
        c.spark(x + 21, y - 22, 16, NAVY)
        c.spark(x + 21, y - 22, 11, GOLD)
    else:
        c.disc(x, y, 25, None, GOLD, 2)
        c.spark(x, y, 33, (*GOLD, 135))
        for sign, color in ((1, IVORY), (-1, GOLD)):
            c.polygon(
                [(x + 23 * sign, y - 29 * sign), (x + 9, y + 7), (x - 9, y - 7)], color
            )
        c.disc(x, y, 6, NAVY)
        c.disc(x, y, 3, GOLD)


def frame(
    height: int, mode: str, title: str, *, crest: ArtSource | None = None
) -> ProfileCanvas:
    """Start a personal card with a localized title and mode emblem.

    Args:
        height: Final card height in design pixels.
        mode: Personal card family.
        title: Catalog key for the title.
        crest: Optional replacement emblem for a selected world.

    Returns:
        The oversampled canvas ready for progress panels.
    """
    image = Image.new("RGB", coords((WIDTH, height)), (17, 26, 47))
    fade(image, (16, 13, 30), [(0, 0), (1, 245)])
    # Keep the headlight clear of the title in this shorter header.
    if scene := open_image(STATIC / "video" / "hsr_bg.jpg"):
        sky = ImageOps.contain(scene, coords((600, 280)), RESAMPLE)
        mask = ImageChops.multiply(
            ramp(
                sky.size, [(0, 0), (0.47, 87), (0.72, 255), (1, 255)], horizontal=True
            ),
            ramp(sky.size, [(0, 255), (0.7, 255), (1, 0)]),
        )
        image.paste(sky, (image.width - sky.width, px(-31)), mask)
    c = ProfileCanvas(image)
    chamfer(c, (10, 10, WIDTH - 10, height - 10), (*GOLD, 115), cut=16)
    _emblem(c, mode, crest)
    brand = tr("HONKAI: STAR RAIL")
    c.label(
        157,
        42,
        brand,
        19,
        GOLD,
        face="bold",
        tracking=2 if brand.isascii() else 0,
        shadow=True,
    )
    c.text(
        154, 91, tr(title), 75, IVORY, face="title", stroke=0.5, shadow=True, limit=520
    )
    return c


def panel(w: int, h: int, tint: Color, strength: int = 82) -> ProfileCanvas:
    """Create a panel with a colored gradient at its left edge.

    Args:
        w: Panel width in design pixels.
        h: Panel height in design pixels.
        tint: RGB accent color.
        strength: Maximum overlay opacity from 0 to 255.

    Returns:
        The oversampled panel canvas.
    """
    image = Image.new("RGB", coords((w, h)), (17, 22, 40))
    fade(image, mix(BLUE, tint, 0.38), [(0, 42), (1, 0)])
    fade(image, tint, [(0, strength), (0.54, 14), (1, 0)], horizontal=True)
    return ProfileCanvas(image)


def paste(c: ProfileCanvas, tile: ProfileCanvas, x: int, y: int, cut: int = 10) -> None:
    """Paste a panel with clipped corners.

    Args:
        c: Destination canvas.
        tile: Completed panel.
        x: Left edge of the panel.
        y: Top edge of the panel.
        cut: Width of each corner cut in design pixels.
    """
    c.im.paste(tile.im, coords((x, y)), clipped_mask(tile.im.size, cut))


def count(
    c: ProfileCanvas,
    x: float,
    y: float,
    current: int,
    total: int,
    size: int,
    *,
    color: Color = IVORY,
    right: bool = False,
    limit: float = 250,
) -> float:
    """Align current and total counts on a common baseline.

    Args:
        c: Destination canvas.
        x: Horizontal anchor.
        y: Vertical center.
        current: Reported current count.
        total: Reported target.
        size: Maximum font size in design pixels.
        color: Color used for the current count.
        right: Right-align the pair at the supplied anchor.
        limit: Maximum allowed width in design pixels.

    Returns:
        The horizontal position just after the drawn count.
    """
    number, cap = f"{current:,}", f" / {total:,}"
    scale = min(1, limit / (width(number, size) + width(cap, size * 0.78)))
    large, small = round(size * scale), round(size * scale * 0.78)
    if right:
        x -= width(number, large) + width(cap, small)
    x += c.text(x, y, number, large, color)
    return x + c.text(x, y + (large - small) * 0.35, cap, small, MUTED)


def meter(
    c: ProfileCanvas,
    x: float,
    y: float,
    end: float,
    current: int,
    total: int,
    accent: Color,
    thickness: int = 6,
) -> None:
    """Draw a narrow rail and a diamond at the reported progress.

    Args:
        c: Destination canvas.
        x: Left edge of the rail.
        y: Vertical center.
        end: Right edge of the rail.
        current: Reported current count.
        total: Reported target. Nonpositive totals omit the rail.
        accent: Color of the filled portion.
        thickness: Rail thickness in design pixels.
    """
    if total <= 0:
        return
    c.line((x, y, end, y), (*BLUE, 68), thickness)
    if current > 0:
        tip = x + (end - x) * min(1, current / total)
        c.line((x, y, tip, y), accent, thickness)
        c.diamond(tip, y, thickness, IVORY)


def check(c: ProfileCanvas, x: float, y: float, color: Color) -> None:
    """Mark a completed objective.

    Args:
        c: Destination canvas.
        x: Horizontal center.
        y: Vertical center.
        color: Color of the completion marker.
    """
    c.disc(x, y, 11, color)
    c.line((x - 6, y, x - 1, y + 5), NAVY, 3)
    c.line((x - 1, y + 5, x + 6, y - 5), NAVY, 3)


def finish(c: ProfileCanvas, height: int) -> Image.Image:
    """Downsample the composed personal card once.

    Args:
        c: Finished canvas.
        height: Final height in pixels.

    Returns:
        A full-resolution RGB card.
    """
    return c.im.resize((WIDTH, height), RESAMPLE)
