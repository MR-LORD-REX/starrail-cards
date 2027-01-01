"""Crop splash art once per layout and use the same painting to tint the glass."""

from __future__ import annotations

import random

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from ...assets_manager import Artwork, open_image
from ...models.options import CharacterOptions, Focus
from ..art import FOCUS, palette
from ..utils import GOLD, INK, RESAMPLE, Canvas, Color, coords, mix, px, ramp
from .utils import Record

LANDSCAPE = (1920, 800)
PORTRAIT = (1080, 1280)


def _artwork_focus(
    art: Image.Image, center: tuple[float, float] | None, zoom: float
) -> Focus:
    if center is None:
        left, top, right, bottom = art.getbbox() or (0, 0, art.width, art.height)
        center = ((left + right) / 2, (top + bottom) / 2)
    try:
        x, y = center
        inside = 0 <= x <= art.width and 0 <= y <= art.height
    except (TypeError, ValueError):
        inside = False
    if not inside:
        raise ValueError("center must be an (x, y) point inside the oriented image.")
    return Focus(x=x / art.width, y=y / art.height, zoom=zoom)



def _glass(
    art: Image.Image, size: tuple[int, int], primary: Color, secondary: Color
) -> Image.Image:
    # Downsample before blurring to keep memory use independent of source resolution.
    tiny = (size[0] // 12, size[1] // 12)
    dim = Image.new("RGB", tiny, mix(INK, secondary, 0.42))
    dim.paste(mix(INK, primary, 0.65), (0, 0, *tiny), ramp(tiny, [(0, 240), (1, 0)]))
    paint = ImageOps.fit(art, tiny, method=RESAMPLE)
    dim.paste(paint, mask=paint.getchannel("A"))
    paint = ImageEnhance.Color(dim.filter(ImageFilter.GaussianBlur(6))).enhance(1.45)
    base = Image.new("RGB", tiny, mix((13, 15, 33), primary, 0.12))
    base.paste(
        mix((14, 14, 34), secondary, 0.10),
        (0, 0, *tiny),
        ramp(tiny, [(0, 0), (0.6, 30), (1, 255)], horizontal=True),
    )
    glass = Image.blend(base, paint, 0.32)
    glass.paste(base, mask=ramp(tiny, [(0, 26), (0.5, 72), (1, 36)]))
    return glass.resize(size, Image.Resampling.BICUBIC)


def _crop(art: Image.Image, focus: Focus, portrait: bool) -> Image.Image:
    if portrait:
        size, target, span = (1080, 650), (715, 157), 1480
    else:
        size, target, span = (830, 800), (224, 215), 1660
    ratio = art.width / (span * focus.zoom)
    left = focus.x * art.width - target[0] * ratio
    top = focus.y * art.height - target[1] * ratio
    box = left, top, left + size[0] * ratio, top + size[1] * ratio
    # A narrow custom painting may end inside the canvas. Feather only the exposed edges.
    for horizontal, start, end, length in (
        (True, left, box[2], art.width),
        (False, top, box[3], art.height),
    ):
        if start < 0 or end > length:
            stops = [
                (0, 0 if start < 0 else 255),
                (0.09, 255),
                (0.91, 255),
                (1, 0 if end > length else 255),
            ]
            feather = ramp(art.size, stops, horizontal=horizontal)
            art.putalpha(ImageChops.multiply(art.getchannel("A"), feather))
    return art.transform(
        coords(size), Image.Transform.EXTENT, box, Image.Resampling.BICUBIC
    )


def backdrop(
    char: Record,
    artwork: Artwork,
    options: CharacterOptions,
    *,
    size: tuple[int, int] | None = None,
    art_bottom: int | None = None,
) -> Canvas:
    """Prepare the shared background without modifying the caller's artwork.

    Args:
        char: Layout values for one character.
        artwork: Prepared public image bytes.
        options: Template, custom painting and focal point.
        size: Override the base dimensions for a scored build.
        art_bottom: Fade the painting out before the benchmark panel.

    Returns:
        An oversampled canvas with the selected crop and sampled background.
    """
    portrait = options.template == 2
    focus = options.focus
    art: Image.Image | None
    if options.artwork is not None:
        # _crop feathers the alpha channel of its input, so take a fresh copy.
        art = ImageOps.exif_transpose(options.artwork).convert("RGBA")
        focus = focus or _artwork_focus(art, options.center, 0.58)
    else:
        art = open_image(artwork.get(char["icon"]["gacha"]))
        if art is None:
            # Missing optional splash art still leaves the full build readable.
            art = Image.new("RGBA", (64, 64))
        focus = focus or FOCUS.get(int(char["id"]), Focus())
    size = size or (PORTRAIT if portrait else LANDSCAPE)
    a, b = palette(art)
    glass = _glass(art, coords(size), a, b)
    crop = _crop(art, focus, portrait)

    # Soft transitions preserve saturated colours at the focal point.
    if portrait:
        vertical = [(0, 255), (0.43, 255), (0.57, 202), (0.72, 60), (0.94, 0), (1, 0)]
        across = [(0, 34), (0.29, 48), (0.49, 202), (0.62, 255), (1, 255)]
    else:
        vertical = [(0, 233), (0.44, 255), (0.55, 236), (0.71, 76), (0.92, 0), (1, 0)]
        across = [(0, 255), (0.45, 255), (0.60, 163), (0.74, 47), (0.99, 0), (1, 0)]
    if art_bottom is not None:
        # A shorter fade leaves the focal point and scale of the splash intact.
        height = min(1.0, px(art_bottom) / crop.height)
        vertical = [(pos * height, alpha) for pos, alpha in vertical] + [(1, 0)]
    fade = ImageChops.multiply(
        ramp(crop.size, vertical), ramp(crop.size, across, horizontal=True)
    )
    mask = ImageChops.multiply(crop.getchannel("A"), fade)
    glass.paste(crop, (0, 0), mask)
    shade = Image.new("L", glass.size, 0)
    top = [
        (0, 203),
        (0.05, 136),
        (0.14, 0),
        (0.48, 0),
        (0.65, 133),
        (0.80, 178),
        (1, 142),
    ]
    left = [(0, 255), (0.36, 237), (0.61, 157), (0.79, 0), (1, 0)]
    if portrait:
        top = [(0, 120), (0.25, 110), (0.58, 136), (0.9, 0), (1, 0)]
        left = [(0, 234), (0.35, 190), (0.60, 0), (1, 0)]
    shade.paste(
        ImageChops.multiply(
            ramp(crop.size, top), ramp(crop.size, left, horizontal=True)
        )
    )
    glass.paste((9, 10, 25), (0, 0, *glass.size), shade)
    canvas = Canvas(glass, artwork)

    # Fine light flecks are deterministic, so repeated exports match pixel for pixel.
    rng = random.Random(char["id"])
    for _ in range(230):
        x, y = rng.uniform(0, size[0]), rng.uniform(0, size[1])
        if portrait and x > 530 and y < 330 or not portrait and x < 405 and y < 405:
            continue
        r = rng.random() ** 4 * 1.65 + 0.45
        canvas.disc(x, y, r, (*GOLD, rng.randint(20, 96)))
    return canvas
