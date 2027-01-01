"""Draw endgame rotations and optional personal clears."""

from __future__ import annotations

from math import ceil

from hoyo.games.hsr.models.calendar import EndgameSchedules, Item
from PIL import Image

from ....assets_manager import ASSETS, Artwork
from ....fonts import current_language
from ....i18n import localized, tr
from ...art import (
    GOLD,
    IVORY,
    MUTED,
    NAVY,
    TILE_INK,
    background,
    chamfer,
    clipped_mask,
    fade,
)
from ...calendar_art import (
    FOOTER,
    GAP,
    HEADER,
    MARGIN,
    MINT,
    PANEL,
    PERIOD_COLORS,
    SECTION,
    WIDTH,
    reward_icon,
    schedule_frame,
    schedule_time,
    section_heading,
)
from ...calendar_modes import Mode
from ...typography import ProfileCanvas, measure
from ...utils import RESAMPLE, Color, coords, mix, px
from ..utils import Progress, RewardGroup, Rotation, groups, reward_groups

LEFT = 144
REWARD_COLUMNS = 10
REWARD_STEP = 90
REWARD_TOP = 44


def _crest(c: ProfileCanvas) -> None:
    """Winged challenge insignia for the title."""
    for side in (-1, 1):
        for i in range(3):
            x, y = 82 + side * (55 - 7 * i), 41 + 15 * i
            c.polygon(
                [
                    (x, y),
                    (82 + side * 19, y + 9),
                    (82 + side * 15, y + 21),
                    (x - side * 12, y + 14),
                ],
                GOLD,
            )
    c.diamond(82, 61, 41, GOLD)
    c.diamond(82, 61, 36, NAVY)
    c.spark(82, 61, 32, IVORY, 0.75)
    c.diamond(82, 61, 10, GOLD)
    c.diamond(82, 61, 6, NAVY)


def _mode_icon(c: ProfileCanvas, mode: Mode, x: float, y: float, side: int) -> None:
    path = ASSETS / "modes" / f"{mode.icon}.png"
    if mode.icon and path.is_file():
        c.sprite(path, x, y, side, tint=mode.accent)
    else:
        c.spark(x, y, side / 2, mode.accent)


def _backdrop(row: Rotation, height: int) -> ProfileCanvas:
    mode = row.mode
    color = mode.accent
    image = Image.new("RGB", coords((PANEL, height)), TILE_INK)
    fade(image, color, [(0, 49), (1, 5)])
    fade(image, color, [(0, 90), (0.10, 57), (0.32, 0), (1, 0)], horizontal=True)
    c = ProfileCanvas(image)
    x, y = 71, row.height / 2
    icon = ASSETS / "modes" / f"{mode.icon}.png"
    if mode.icon and icon.is_file():
        c.sprite(icon, PANEL - 106, y + 15, 221, tint=color, opacity=0.075)
    for dx, alpha in ((0, 38), (15, 19)):
        c.polygon(
            [
                (140 + dx, 0),
                (148 + dx, 0),
                (96 + dx, row.height),
                (88 + dx, row.height),
            ],
            (*color, alpha),
        )
    c.disc(x, y, 51, (*NAVY, 172), (*color, 90))
    c.disc(x, y, 44, (*NAVY, 102), (*color, 195))
    for angle in (18, 198):
        c.draw.arc(
            coords((x - 51, y - 51, x + 51, y + 51)),
            angle,
            angle + 67,
            color,
            width=px(2),
        )
    for dx in (-51, 51):
        c.diamond(x + dx, y, 4, color)
    _mode_icon(c, mode, x, y, 65)
    return c


def _progress(tile: ProfileCanvas, progress: Progress, center: float) -> None:
    left, right = 700, PANEL - 12
    mid = (left + right) / 2
    tile.line((left, center - 24, left, center + 24), (*MUTED, 80))
    show_ratio = bool(progress.ratio or progress.extra)
    if progress.label:
        tile.label(
            mid,
            center - 14 if show_ratio else center,
            progress.label,
            21,
            MINT,
            face="bold",
            anchor="m",
            limit=right - left - 8,
            min_size=17,
        )
    if not show_ratio:
        return
    y = center + 12 if progress.label else center
    size = 30
    limit = right - left - 40 - (45 if progress.extra else 0)
    while size > 17 and measure(progress.ratio, size, "bold") > limit:
        size -= 1
    length = min(limit, measure(progress.ratio, size, "bold"))
    x = (
        mid
        - (length + (39 if progress.ratio else 0) + (43 if progress.extra else 0)) / 2
    )
    if progress.ratio:
        tile.sprite(ASSETS / "extra" / "star.png", x + 16, y, 43)
        tile.label(x + 39, y, progress.ratio, size, IVORY, face="bold", limit=limit)
        x += 39 + length
    if progress.extra:
        extra = ASSETS / "extra" / "extra_star.png"
        if extra.is_file():
            tile.sprite(extra, x + 24, y, 40)
        else:
            tile.label(x + 24, y, "+1", 24, MUTED, face="bold", anchor="m")


def _items(
    c: ProfileCanvas, x: int, y: int, width: int, items: tuple[Item, ...], art: Artwork
) -> None:
    if not items:
        c.label(
            x + width / 2,
            y + 41,
            tr("Rewards not listed"),
            23,
            MUTED,
            anchor="m",
            limit=width - 16,
            min_size=16,
        )
        return
    for start in range(0, len(items), REWARD_COLUMNS):
        chunk = items[start : start + REWARD_COLUMNS]
        step = min(108, width // len(chunk))
        left = x + (width - step * len(chunk)) // 2
        for i, item in enumerate(chunk):
            reward_icon(c, item, art, left + i * step + 3, y, step - 6)
        y += REWARD_STEP


def _reward_height(items: tuple[Item, ...]) -> int:
    return max(1, ceil(len(items) / REWARD_COLUMNS)) * REWARD_STEP


def _row(
    c: ProfileCanvas, row: Rotation, y: int, color: Color, art: Artwork, inline: bool
) -> int:
    items = row.rewards if inline else ()
    height = row.height + (_reward_height(items) if inline else 0)
    tile = _backdrop(row, height)
    tall_marks = current_language() in {"th", "vi"}
    tile.label(
        LEFT,
        24 if tall_marks else 27,
        tr(row.mode.name),
        34,
        IVORY,
        face="bold",
        shadow=True,
        limit=482,
        min_size=20,
    )
    for i, line in enumerate(row.title):
        tile.label(
            LEFT,
            (65 if tall_marks else 61) + i * 27,
            line,
            row.title_size,
            row.mode.accent,
            face="bold",
        )
    time = row.schedule.time
    schedule_time(
        tile,
        time.starts_at,
        time.ends_at,
        row.countdown,
        color,
        LEFT,
        row.height - 23,
        right=684 if row.progress else PANEL - 17,
    )
    if row.progress:
        _progress(tile, row.progress, row.height / 2 + 22)
    if inline:
        _items(tile, 0, row.height, PANEL, items, art)
    c.im.paste(tile.im, coords((MARGIN, y)), clipped_mask(tile.im.size, 9))
    chamfer(
        c,
        (MARGIN, y, WIDTH - MARGIN - 0.5, y + height - 0.5),
        (*row.mode.accent, 132),
        cut=9,
    )
    return height


def _reward_heading(
    c: ProfileCanvas, x: int, y: int, width: int, modes: list[Mode]
) -> None:
    size = 22
    while (
        size > 15 and sum(40 + measure(tr(m.name), size, "bold") for m in modes) > width
    ):
        size -= 1
    length = sum(40 + measure(tr(m.name), size, "bold") for m in modes)
    left = x + (width - length) / 2
    for mode in modes:
        _mode_icon(c, mode, left + 16, y, 24)
        left += 40 + c.label(
            left + 34, y, tr(mode.name), size, mode.accent, face="bold"
        )


def _reward_bands(bundles: list[RewardGroup]) -> list[list[RewardGroup]]:
    # Adjacent bundles share a band only if every icon and label has room.
    if (
        len(bundles) == 2
        and sum(len(b.items) for b in bundles) <= REWARD_COLUMNS
        and all(
            len(b.items) * 89
            >= sum(40 + measure(tr(m.name), 18, "bold") for m in b.modes)
            for b in bundles
        )
    ):
        return [bundles]
    return [[b] for b in bundles]


def _band(c: ProfileCanvas, band: list[RewardGroup], y: int, art: Artwork) -> int:
    x = MARGIN
    count = sum(len(b.items) for b in band)
    height = REWARD_TOP + _reward_height(band[0].items)
    for i, bundle in enumerate(band):
        if i == len(band) - 1:
            width = WIDTH - MARGIN - x
        else:
            width = round((PANEL - GAP) * len(bundle.items) / count)
        c.rect(
            (x, y, x + width - 1, y + height - 1),
            mix(NAVY, bundle.modes[0].accent, 0.09),
            6,
        )
        _reward_heading(c, x, y + 22, width, bundle.modes)
        _items(c, x, y + REWARD_TOP, width, bundle.items, art)
        x += width + GAP
    return height


@localized
def render(
    data: EndgameSchedules,
    artwork: Artwork,
    *,
    personal: bool = False,
) -> Image.Image:
    """Render endgame rotations and rewards for the response's server time.

    Args:
        data: Typed HoYoLAB endgame schedule listing.
        artwork: Preloaded public reward images keyed by URL.
        personal: Show reported clear counts and extra stars when enabled.

    Returns:
        One RGB image with height determined by the visible rotations.

    Raises:
        ValueError: A time is naive or an interval is invalid.
    """
    periods = groups(data, personal=personal)
    rows = [row for period in periods.values() for row in period]
    bands = _reward_bands(reward_groups(rows))
    height = HEADER + FOOTER + SECTION * len(periods) + (len(rows) - len(periods)) * GAP
    height += sum(row.height for row in rows)
    if bands:
        height += SECTION + sum(REWARD_TOP + _reward_height(b[0].items) for b in bands)
        height += (len(bands) - 1) * GAP
    elif rows:
        height += sum(_reward_height(row.rewards) for row in rows)
    else:
        height += 100

    canvas = background(WIDTH, height)
    _crest(canvas)
    schedule_frame(
        canvas,
        height,
        tr("My Endgame") if personal else tr("Endgame Schedule"),
        data.server_time,
    )
    y = HEADER
    if not rows:
        canvas.label(
            WIDTH / 2,
            y + 50,
            tr("No rotations scheduled"),
            30,
            IVORY,
            face="bold",
            anchor="m",
        )
    for period, section in periods.items():
        color = PERIOD_COLORS[period]
        section_heading(canvas, tr(period), y, color)
        y += SECTION
        for i, row in enumerate(section):
            if i:
                y += GAP
            y += _row(canvas, row, y, color, artwork, inline=not bands)
    if bands:
        section_heading(canvas, tr("Rewards per rotation"), y, GOLD)
        y += SECTION
        for band in bands:
            y += _band(canvas, band, y, artwork) + GAP
    return canvas.im.resize((WIDTH, height), RESAMPLE)
