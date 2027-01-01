"""Shared crops, character focus points, palettes and masks."""

from __future__ import annotations

import colorsys
import math
import random
from struct import iter_unpack

from PIL import Image, ImageChops, ImageDraw, ImageOps

from ..assets_manager import ASSETS, ArtSource, open_image
from ..models.options import Focus
from .typography import ProfileCanvas
from .utils import RESAMPLE, Color, coords, mix, px, ramp

# The face often lies well away from the centre in the square gacha artwork.
FOCUS = {
    1510: Focus(x=0.435, y=0.356, zoom=1.09),
    1502: Focus(x=0.437, y=0.388, zoom=1.03),
    1506: Focus(x=0.483, y=0.368, zoom=1.05),
    1005: Focus(x=0.489, y=0.311, zoom=1.05),
    1307: Focus(x=0.403, y=0.318, zoom=1.14),
    1410: Focus(x=0.305, y=0.359, zoom=1.11),
    1308: Focus(x=0.502, y=0.239, zoom=0.88),
    1415: Focus(x=0.511, y=0.538, zoom=1.21),
    1414: Focus(x=0.476, y=0.356, zoom=0.97),
    1213: Focus(x=0.584, y=0.307, zoom=0.93),
    1221: Focus(x=0.510, y=0.424, zoom=1.03),
    1511: Focus(x=0.382, y=0.428, zoom=1.13),
}


def palette(art: Image.Image) -> tuple[Color, Color]:
    """Find two contrasting chromatic swatches, ignoring transparent margins."""
    small = art.resize((96, 96), RESAMPLE)
    colors = small.convert("RGB").quantize(24, Image.Quantize.MEDIANCUT).convert("RGB")
    counts: dict[Color, int] = {}
    pixels = iter_unpack("BBB", colors.tobytes())
    for color, alpha in zip(pixels, small.getchannel("A").tobytes()):
        if alpha > 150:
            counts[color] = counts.get(color, 0) + 1

    def score(rgb: Color) -> float:
        _, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in rgb))
        return counts[rgb] ** 0.48 * s * min(v * 2, 1)

    ranked = sorted(counts, key=score, reverse=True)
    first = ranked[0] if ranked else (99, 103, 174)
    a = colorsys.rgb_to_hsv(*first)[0]
    for rgb in ranked[1:]:
        b = colorsys.rgb_to_hsv(*rgb)[0]
        if 0.17 < abs(a - b) < 0.83 and max(rgb) > 60:
            return first, rgb
    return first, (87, 113, 190)


STATIC = ASSETS / "enka_profile"
NAVY = (12, 17, 32)
GOLD = (251, 218, 159)
IVORY = (255, 250, 240)
MUTED = (193, 207, 227)
BLUE = (122, 154, 206)
TILE_INK = (15, 20, 34)
# The tighter profile crop can need a small shift from the full-card framing.
PROFILE_FOCUS = {
    1415: Focus(x=0.505, y=0.548, zoom=1.21),
}
PORTRAIT_WIDTH = 142

ELEMENTS: dict[str, tuple[str, Color]] = {
    "Physical": ("physical", (174, 200, 224)),
    "Fire": ("fire", (255, 137, 106)),
    "Ice": ("ice", (127, 214, 254)),
    "Thunder": ("lightning", (214, 151, 255)),
    "Wind": ("wind", (114, 220, 177)),
    "Quantum": ("quantum", (167, 156, 255)),
    "Imaginary": ("imaginary", (248, 218, 125)),
}
RARITIES = {
    3: (155, 204, 251),
    4: (219, 180, 255),
    5: GOLD,
}


def trim_alpha(image: Image.Image) -> Image.Image:
    return image.crop(image.getchannel("A").getbbox() or (0, 0, *image.size))


def disc_image(source: Image.Image, side: int) -> Image.Image:
    """Fit a round player or character icon without stretching it."""
    size = coords((side, side))
    image = ImageOps.contain(trim_alpha(source), size, RESAMPLE)
    result = Image.new("RGBA", size)
    result.paste(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).ellipse((0, 0, size[0] - 1, size[1] - 1), fill=255)
    result.putalpha(ImageChops.multiply(result.getchannel("A"), mask))
    return result


def _chamfer_points(w: float, h: float, cut: float) -> tuple[tuple[float, float], ...]:
    return (
        (cut, 0),
        (w - cut, 0),
        (w, cut),
        (w, h - cut),
        (w - cut, h),
        (cut, h),
        (0, h - cut),
        (0, cut),
    )


def clipped_mask(size: tuple[int, int], cut: int) -> Image.Image:
    w, h = size
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).polygon(_chamfer_points(w - 1, h - 1, px(cut)), fill=255)
    return mask


def chamfer(
    canvas: ProfileCanvas,
    rect: tuple[float, float, float, float],
    color: Color,
    *,
    cut: float,
    thickness: float = 1,
) -> None:
    x, y, right, bottom = rect
    points = [
        coords((x + dx, y + dy))
        for dx, dy in _chamfer_points(right - x, bottom - y, cut)
    ]
    canvas.draw.line(points + points[:1], color, width=px(thickness))


def fade(
    image: Image.Image,
    color: Color,
    stops: list[tuple[float, int]],
    *,
    horizontal: bool = False,
) -> None:
    image.paste(
        color, (0, 0, *image.size), ramp(image.size, stops, horizontal=horizontal)
    )


def _gradient(size: tuple[int, int], top: Color, bottom: Color) -> Image.Image:
    image = Image.new("RGB", size, bottom)
    fade(image, top, [(0, 255), (1, 0)])
    return image


def background(width: int, height: int, banner: ArtSource | None = None) -> ProfileCanvas:
    small = (width // 5, height // 5)
    image = _gradient(small, (17, 26, 47), (11, 13, 27))
    glow = Image.new("L", small)
    glow.putdata(
        [
            round(
                132
                * math.exp(
                    -(((x / small[0] - 0.87) * 2.3) ** 2)
                    - ((y / small[1] - 0.77) * 2.9) ** 2
                )
            )
            for y in range(small[1])
            for x in range(small[0])
        ]
    )
    image.paste((46, 34, 66), (0, 0, *small), glow)
    canvas = ProfileCanvas(
        image.resize(coords((width, height)), Image.Resampling.BICUBIC)
    )

    if personal := open_image(banner):
        # HoYoLAB's vertical player wallpapers carry the illustration at the top.
        banner_width = 480
        target = coords((banner_width, 222))
        scene = ImageOps.fit(personal, target, method=RESAMPLE, centering=(0.5, 0))
        mask = ImageChops.multiply(
            ramp(target, [(0, 224), (0.57, 243), (0.76, 143), (1, 0)]),
            ramp(target, [(0, 0), (0.29, 100), (0.53, 248), (1, 252)], horizontal=True),
        )
        canvas.im.paste(
            scene,
            (px(width - banner_width), 0),
            ImageChops.multiply(scene.getchannel("A"), mask),
        )
    elif backdrop := open_image(STATIC / "video" / "hsr_bg.jpg"):
        target = coords((width, 308))
        scene = ImageOps.fit(backdrop, target, method=RESAMPLE, centering=(0.56, 0.44))
        sky = ImageChops.multiply(
            ramp(target, [(0, 125), (0.16, 233), (0.56, 232), (0.73, 123), (1, 0)]),
            ramp(
                target,
                [(0, 36), (0.32, 48), (0.53, 110), (0.72, 215), (1, 252)],
                horizontal=True,
            ),
        )
        canvas.im.paste(scene, (0, 0), sky)

    rng = random.Random(261917)
    for _ in range(115):
        x, y = rng.uniform(0, width), rng.uniform(0, height)
        if y > 225 and 24 < x < width - 24:
            continue
        canvas.disc(x, y, rng.uniform(0.35, 0.9), (*MUTED, rng.randint(42, 98)))
    return canvas


def _splash_crop(source: Image.Image, height: int, character_id: int) -> Image.Image:
    focus = PROFILE_FOCUS.get(character_id) or FOCUS.get(character_id)
    if focus is None:
        bounds = source.getchannel("A").getbbox()
        if bounds:
            cx = (bounds[0] + bounds[2]) / (2 * source.width)
            cy = (bounds[1] + (bounds[3] - bounds[1]) * 0.32) / source.height
            focus = Focus(x=0.36 * cx + 0.32, y=0.45 * cy + 0.19, zoom=1)
        else:
            focus = Focus(x=0.5, y=0.35, zoom=1)
    # Keep the face in the same place across the tiles even when the source art is
    # off-centre. Focus coordinates are shared with the full character cards.
    units_per_pixel = source.width / (650 * focus.zoom)
    left = source.width * focus.x - 58 * units_per_pixel
    top = source.height * focus.y - (height * 0.43) * units_per_pixel
    return source.transform(
        coords((PORTRAIT_WIDTH, height)),
        Image.Transform.EXTENT,
        (
            left,
            top,
            left + PORTRAIT_WIDTH * units_per_pixel,
            top + height * units_per_pixel,
        ),
        Image.Resampling.BICUBIC,
    )


def tile_backdrop(
    width: int,
    height: int,
    character_id: int,
    element_color: Color,
    splash: Image.Image | None,
    portrait: Image.Image | None,
    figure: Image.Image | None = None,
) -> tuple[ProfileCanvas, Color]:
    crop: Image.Image | None
    if figure is not None:
        # Native character previews have consistent framing and a transparent base.
        crop = ImageOps.fit(
            figure,
            coords((PORTRAIT_WIDTH, height)),
            method=RESAMPLE,
            centering=(0.5, 0),
        )
    else:
        crop = (
            _splash_crop(splash, height, character_id) if splash is not None else None
        )
    source = crop or portrait
    swatch, secondary = palette(source) if source else (element_color, BLUE)
    accent = mix(swatch, element_color, 0.65)
    art = _gradient(
        coords((width, height)), mix(TILE_INK, swatch, 0.29), mix(NAVY, secondary, 0.13)
    )
    fade(
        art,
        mix(TILE_INK, secondary, 0.2),
        [(0, 0), (0.35, 0), (1, 208)],
        horizontal=True,
    )
    art.paste(
        mix(NAVY, swatch, 0.5),
        (0, 0, px(PORTRAIT_WIDTH), art.height),
        ramp(
            coords((PORTRAIT_WIDTH, height)),
            [(0, 204), (0.56, 131), (1, 0)],
            horizontal=True,
        ),
    )
    tile = ProfileCanvas(art)
    if crop:
        alpha = ImageChops.multiply(
            crop.getchannel("A"),
            ramp(
                crop.size, [(0, 255), (0.65, 255), (0.81, 128), (1, 0)], horizontal=True
            ),
        )
        art.paste(crop, (0, 0), alpha)
    elif portrait:
        tile.disc(61, height / 2, 52, (14, 21, 38), (*accent, 220), 1.35)
        tile.put(disc_image(portrait, 100), 61, height / 2)
    else:
        tile.disc(61, height / 2, 45, None, (*accent, 110), 1)
        tile.disc(61, height / 2, 39, None, (*accent, 68), 1)
        tile.spark(61, height / 2, 19, (*accent, 172))
    fade(art, NAVY, [(0, 0), (0.72, 0), (1, 135)])
    return tile, accent
