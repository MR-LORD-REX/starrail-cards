"""Pillow rendering for the two showcase formats. No network activity during drawing."""

from __future__ import annotations

from PIL import Image

from ...assets_manager import ASSETS, Artwork
from ...i18n import tr
from ...models.options import CharacterOptions
from ..utils import (
    GOLD,
    INK,
    PATH_NAMES,
    RESAMPLE,
    RULE,
    SILVER,
    WHITE,
    Canvas,
    fit_size,
)
from ._backdrop import LANDSCAPE, PORTRAIT, backdrop
from ._equipment import draw_attributes, light_cone, relics
from ._traces import portrait_tree, tree
from .utils import Record, eidolons, image_url


def _name(c: Canvas, text: str, x: int, y: int, w: int) -> None:
    # Some forms have two full names separated by a dot. Keep both readable.
    size = fit_size(text, 96, w, "title")
    for separator in (" • ", " · "):
        if size < 57 and separator in text:
            left, right = text.split(separator, 1)
            c.text(x, y - 22, left, 59, face="title", limit=w, shadow=True, stroke=0.5)
            c.text(x + 1, y + 31, right, 33, GOLD, limit=w, shadow=True)
            return
    if "★" in text:
        # The title font has no star glyph.
        left, right = text.split("★", 1)
        size = fit_size(left + "M" + right, 96, w, "title")
        advance = c.text(x, y, left, size, face="title", shadow=True, stroke=0.5)
        c.sprite(
            ASSETS / "extra" / "star.png", x + advance + size * 0.33, y, size * 0.9
        )
        c.text(
            x + advance + size * 0.66,
            y,
            right,
            size,
            face="title",
            shadow=True,
            stroke=0.5,
        )
        return
    c.text(x, y, text, size, face="title", shadow=True, stroke=0.5)


def _identity(
    c: Canvas, player: Record, char: Record, x: int, y: int, w: int, *,
    include_eidolons: bool = True,
) -> None:
    # A star trail, level, and title remain outside the image's focal area.
    for i in range(char["rarity"]):
        c.sprite(ASSETS / "extra" / "star.png", x + 15 + i * 32, y, 48)
    level_x = x + 36 * char["rarity"] + 3
    c.line((level_x - 5, y - 12, level_x - 5, y + 12), RULE, 2)
    c.text(level_x + 11, y, tr("Lv. {level}", level=char["level"]), 31, WHITE, shadow=True, limit=x + w - level_x - 11)
    _name(c, char["name"], x, y + 79, w)
    element = char["element"].replace("Thunder", "Lightning")
    path = char["path"]
    cy = y + 158
    c.sprite(ASSETS / "elements" / (element.lower() + ".png"), x + 17, cy, 38)
    tw = c.text(x + 46, cy, tr(element), 29, shadow=True, limit=(w - 146) * 0.54)
    cx = x + tw + 72
    c.diamond(cx, cy, 4, GOLD)
    c.sprite(ASSETS / "paths" / (path.lower() + ".webp"), cx + 43, cy, 42)
    c.text(cx + 74, cy, tr(PATH_NAMES[path]), 29, shadow=True, limit=x + w - cx - 74)

    if include_eidolons:
        _eidolon_row(c, char, x, y + 231, w)
    # Do not make the UID conditional on the nickname. Each is independently optional.
    nickname, uid = player.get("nickname"), player.get("uid")
    if nickname or uid:
        c.spark(x + 7, 37, 11)
    uid_x: float = x + 26
    if nickname:
        length = c.text(x + 26, 37, nickname, 26, WHITE, limit=170, shadow=True)
        if uid:
            c.line((x + length + 44, 27, x + length + 44, 47), (*WHITE, 166), 1.5)
            uid_x = x + length + 63
    if uid:
        c.text(uid_x, 37, f"UID {uid}", 24, SILVER, face="regular", shadow=True, limit=x + w - uid_x)


def _eidolon_row(c: Canvas, char: Record, x: int, ey: int, w: int) -> None:
    c.rect((x, ey - 19, x + 57, ey + 19), GOLD, 6)
    c.text(x + 28.5, ey, f"E{char['eidolons_unlocked']}", 28, INK, anchor="m")
    slots = eidolons(char)
    has_affinity = len(slots) > 6
    r = 24 if has_affinity else 28
    left = x + (97 if has_affinity else 105)
    right = x + w - (31 if has_affinity else 30)
    if slots:
        c.line((left, ey, right, ey), RULE)
    for i, item in enumerate(slots):
        ex = left + (right - left) * i / (6 if has_affinity else 5)
        active = item.get("unlocked", item.get("is_unlocked", False))
        accent = GOLD
        if i == 6:
            accent = (150, 237, 255)
            c.disc(ex, ey, r + 4, (*INK, 192), (*accent, 165), 1.5)
            c.spark(ex, ey - r - 4, 6, accent)
        c.disc(ex, ey, r, (*INK, 215), accent if active else (*SILVER, 96), 1.5)
        if url := image_url(item):
            c.sprite(c.artwork.get(url), ex, ey, r * 1.5, opacity=1 if active else 0.56)
        if active:
            c.diamond(ex, ey + r, 4, accent)


def _separator(c: Canvas, x: int, y1: int, y2: int) -> None:
    mid = (y1 + y2) / 2
    c.line((x, y1, x, mid - 15), (*WHITE, 62))
    c.line((x, mid + 15, x, y2), (*WHITE, 62))
    c.spark(x, mid, 11, (*GOLD, 188), 0.58)


def _horizontal(c: Canvas, char: Record, player: Record):
    _identity(c, player, char, 35, 505, 455)
    c.heading(536, 44, 395, tr("LIGHT CONE"))
    light_cone(c, char, 536, 86, 395, 185)
    c.heading(536, 322, 395, tr("TRACES"))
    tree(c, char, 503, 350, 444, 430)
    _separator(c, 956, 33, 766)
    draw_attributes(c, char, 982, 23, 319, 750)
    _separator(c, 1326, 33, 766)
    relics(c, char, 1351, 23, 542, 750)


def _vertical(c: Canvas, char: Record, player: Record):
    _identity(c, player, char, 32, 103, 465)
    light_cone(c, char, 33, 402, 455, 159)
    portrait_tree(c, char, 1048, 361)
    c.line((32, 593, 520, 593), RULE)
    c.line((560, 593, 1048, 593), RULE)
    c.spark(540, 593, 11, GOLD, 1.35)
    draw_attributes(c, char, 32, 608, 378, 644)
    _separator(c, 437, 625, 1246)
    relics(c, char, 462, 608, 586, 644)


def _base(
    char: Record,
    player: Record,
    artwork: Artwork,
    options: CharacterOptions,
) -> Image.Image:
    c = backdrop(char, artwork, options)
    if options.template == 2:
        _vertical(c, char, player)
        return c.im.resize(PORTRAIT, RESAMPLE)
    _horizontal(c, char, player)
    return c.im.resize(LANDSCAPE, RESAMPLE)
