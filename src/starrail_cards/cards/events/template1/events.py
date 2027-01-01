"""Draw public or personal events using prepared resources."""

from __future__ import annotations

from hoyo.games.hsr.models.calendar import Events
from PIL import Image, ImageOps

from ....assets_manager import Artwork
from ....i18n import localized, tr
from ...art import (
    BLUE,
    GOLD,
    IVORY,
    NAVY,
    RARITIES,
    TILE_INK,
    background,
    chamfer,
    clipped_mask,
    fade,
    open_image,
    palette,
    trim_alpha,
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
from ...typography import ProfileCanvas, clean_text, fit_two_lines, measure
from ...utils import RESAMPLE, Color, coords, mix, px
from ..utils import PER_LINE, SPAN, TEXT_X, Progress, Row, groups

SKY = (147, 207, 255)


def _calendar(c: ProfileCanvas) -> None:
    """Gold twin-ring calendar, echoing the pass on the Warp Schedule."""
    c.rect((45, 35, 118, 97), GOLD, 7)
    c.rect((49, 52, 114, 93), NAVY, 4)
    for x in (62, 101):
        c.rect((x - 5, 23, x + 5, 45), NAVY, 5)
        c.rect((x - 3, 25, x + 3, 43), IVORY, 3)
    for x in (58, 70):
        for y in (62, 73, 84):
            c.rect((x - 3, y - 3, x + 3, y + 3), GOLD, 1)
    c.spark(93, 73, 18, GOLD)
    c.diamond(93, 73, 4, NAVY)
    c.spark(124, 30, 8, IVORY)
    c.spark(39, 85, 7, GOLD)


def _dial(tile: ProfileCanvas, cy: int, accent: Color) -> None:
    """Concentric broken arcs around the featured item."""
    cx = 93
    for r, alpha in ((69, 92), (76, 65), (105, 45)):
        tile.disc(cx, cy, r, None, (*accent, alpha))
    for angle in (12, 192):
        tile.draw.arc(
            coords((cx - 76, cy - 76, cx + 76, cy + 76)),
            angle,
            angle + 49,
            (*accent, 204),
            px(2),
        )
    for dx in (-76, 76):
        tile.diamond(cx + dx, cy, 4, accent)
    for dx, dy, size in [(-56, -43, 6), (49, -54, 4), (57, 34, 7), (-53, 37, 3)]:
        tile.spark(cx + dx, cy + dy, size, (*IVORY, 213))


def _ribbon(c: ProfileCanvas, y: int, label: str, accent: Color) -> None:
    if measure(label, 16, "bold") > 156:
        lines, size = fit_two_lines(label, 156, 18, 14, "bold")
    else:
        lines, size = [label], 25
    half = 23 if len(lines) > 1 else 17
    y -= half - 17
    c.polygon(
        [
            (5, y),
            (16, y - half),
            (170, y - half),
            (181, y),
            (170, y + half),
            (16, y + half),
        ],
        (*NAVY, 240),
    )
    for dy in (-half, half):
        c.line((16, y + dy, 170, y + dy), (*accent, 210))
    for index, line in enumerate(lines):
        cy = y + (index - (len(lines) - 1) / 2) * 21
        c.label(
            93, cy, line, size, accent, face="bold", anchor="m", limit=156, min_size=16
        )


def _bonus(tile: ProfileCanvas, y: int, multiple: int, color: Color) -> None:
    # The native 40px multiplier icon blurs at this size.
    tile.diamond(93, y, 57, color)
    tile.diamond(93, y, 53, NAVY)
    tile.disc(93, y, 43, NAVY, color, 2)
    tile.disc(93, y, 38, (*color, 30), (*color, 125))
    tile.text(93, y, f"\u00d7{multiple}", 48, IVORY, face="bold", anchor="m", limit=68)


def _gift(tile: ProfileCanvas, cy: int, accent: Color) -> None:
    for dx in (-1, 1):
        x = 93 + 16 * dx
        tile.draw.ellipse(
            coords((x - 14, cy - 34, x + 14, cy - 12)), outline=accent, width=px(6)
        )
    tile.rect((53, cy - 13, 133, cy + 3), accent, 3)
    tile.rect((59, cy + 7, 127, cy + 38), accent, 3)
    tile.rect((88, cy - 13, 98, cy + 38), NAVY)
    tile.spark(93, cy - 9, 14, IVORY)
    tile.spark(132, cy - 35, 10, IVORY)
    tile.spark(58, cy - 29, 5, GOLD)


def _panel(row: Row, artwork: Artwork) -> tuple[ProfileCanvas, Color]:
    hero = row.hero
    image = open_image(artwork.get(hero.icon if hero else row.emblem))
    extra = row.event.model_extra or {}
    multiple = extra.get("drop_multiple") or 0
    accent = (
        RARITIES.get(hero.rarity or 0, GOLD)
        if hero
        else (SKY if multiple > 1 else RARITIES[4])
    )
    swatch, secondary = palette(image) if hero and image else (accent, BLUE)
    tint = mix(swatch, accent, 0.37)
    art = Image.new("RGB", coords((PANEL, row.height)), mix(TILE_INK, secondary, 0.10))
    fade(art, mix(TILE_INK, tint, 0.22), [(0, 255), (1, 0)])
    fade(art, tint, [(0, 143), (0.1, 100), (0.27, 0), (1, 0)], horizontal=True)
    tile = ProfileCanvas(art)
    for x, opacity in ((209, 28), (222, 15)):
        tile.polygon(
            [(x, 0), (x + 9, 0), (x - 68, row.height), (x - 77, row.height)],
            (*accent, opacity),
        )
    tile.line((0, row.height - 1, PANEL, row.height - 1), (*tint, 126))
    cy = row.height // 2
    label = ""
    if hero:
        label = f"\u00d7{hero.quantity:,}" if hero.quantity else clean_text(hero.name)
    if label:
        cy -= 13
    _dial(tile, cy, accent)
    if image and hero:
        tile.put(
            ImageOps.contain(trim_alpha(image), coords((116, 116)), RESAMPLE),
            93,
            cy - 5,
        )
    elif multiple > 1:
        _bonus(tile, cy, multiple, accent)
    elif not hero and (not image or image.width <= 60):
        _gift(tile, cy, accent)
    elif image:
        tile.sprite(artwork[row.emblem], 93, cy, 92, tint=accent)
    else:
        tile.spark(93, cy - 10, 35, accent)
        if hero and hero.quantity:
            tile.label(
                93,
                cy + 34,
                hero.name or f"#{hero.id}",
                19,
                IVORY,
                anchor="m",
                face="bold",
                limit=155,
                min_size=13,
            )
    if label:
        _ribbon(tile, cy + 68, label, accent)
    return tile, tint


def _progress(c: ProfileCanvas, progress: Progress, y: int) -> None:
    color = MINT if progress.complete else GOLD
    x: float = TEXT_X
    if progress.status:
        if progress.complete:
            c.disc(x + 10, y, 10, color)
            c.line((x + 4, y, x + 9, y + 4), NAVY, 2)
            c.line((x + 9, y + 4, x + 16, y - 5), NAVY, 2)
            x += 29
        x += (
            c.label(
                x, y, progress.status, 23, color, face="bold", limit=280, min_size=17
            )
            + 18
        )
    if not progress.count:
        return
    current, total = progress.count
    right: float = PANEL - 18
    right -= (
        c.label(
            right,
            y,
            f"{current:,} / {total:,}",
            25,
            IVORY,
            face="bold",
            anchor="r",
            limit=170,
            min_size=16,
        )
        + 18
    )
    c.rect((x, y - 5, right, y + 5), (66, 78, 104), 2)
    if current:
        c.rect(
            (x, y - 5, x + (right - x) * max(0, min(current / total, 1)), y + 5),
            color,
            2,
        )
    if total <= 24:
        for i in range(1, total):
            tick = x + i * (right - x) / total
            c.line((tick, y - 5, tick, y + 5), NAVY, 2)


def _rewards(tile: ProfileCanvas, row: Row, artwork: Artwork) -> None:
    top = row.rule_y
    height = row.content_height
    if row.rewards:
        if len(row.rewards) == 1:
            reward = row.rewards[0]
            reward_icon(tile, reward, artwork, TEXT_X, top + 8, 79)
            tile.label(
                TEXT_X + 98,
                top + height / 2,
                clean_text(reward.name) or f"#{reward.id}",
                28,
                IVORY,
                face="bold",
                limit=SPAN - 98,
                min_size=19,
            )
            return
        for i, reward in enumerate(row.rewards):
            row_number, column = divmod(i, PER_LINE)
            reward_icon(
                tile,
                reward,
                artwork,
                TEXT_X + column * 89,
                top + 8 + row_number * 94,
                78,
            )
        return

    count = row.chances
    lines = row.details
    y = top + height / 2 - row.detail_spacing / 2 * (len(lines) - 1 + bool(count))
    for line in lines:
        tile.label(
            TEXT_X,
            y,
            line,
            24 if row.hero else 23,
            IVORY,
            face="bold" if row.hero else "regular",
        )
        y += row.detail_spacing
    if count:
        tile.label(
            TEXT_X,
            y + 3,
            tr("{count} bonus chances", count=count),
            22,
            GOLD,
            face="bold",
        )


def _event(c: ProfileCanvas, y: int, row: Row, color: Color, artwork: Artwork) -> None:
    tile, tint = _panel(row, artwork)
    for index, line in enumerate(row.title):
        tile.label(
            TEXT_X,
            27 + index * 33,
            line,
            row.title_size,
            IVORY,
            face="bold",
            shadow=True,
        )
    schedule_time(
        tile,
        row.event.time.starts_at,
        row.event.time.ends_at,
        row.countdown,
        color,
        TEXT_X,
        row.rule_y - 21,
    )
    tile.line((TEXT_X, row.rule_y, PANEL - 17, row.rule_y), (*BLUE, 121))
    _rewards(tile, row, artwork)
    if row.progress:
        _progress(tile, row.progress, row.height - 22)
    c.im.paste(tile.im, coords((MARGIN, y)), clipped_mask(tile.im.size, 9))
    chamfer(
        c,
        (MARGIN, y, WIDTH - MARGIN - 0.5, y + row.height - 0.5),
        (*mix(tint, IVORY, 0.35), 119),
        cut=9,
    )


@localized
def render(
    data: Events,
    artwork: Artwork,
    *,
    personal: bool = False,
) -> Image.Image:
    """Draw the event calendar using the response's language and server clock.

    Args:
        data: Typed HoYoLAB event listing.
        artwork: Preloaded reward and emblem images keyed by URL.
        personal: Include private progress and status when explicitly enabled.

    Returns:
        One RGB image with height determined by the visible events.

    Raises:
        ValueError: A time is naive or an interval is invalid.
    """
    layout = groups(data, personal=personal)
    height = (
        HEADER
        + FOOTER
        + sum(
            SECTION + sum(row.height for row in rows) + (len(rows) - 1) * GAP
            for rows in layout.values()
        )
    )
    if not layout:
        height += 105
    canvas = background(WIDTH, height)
    versions = {event.version for event in data.events}
    _calendar(canvas)
    schedule_frame(
        canvas,
        height,
        tr("My Events") if personal else tr("Event Calendar"),
        data.server_time,
        next(iter(versions)) if len(versions) == 1 else "",
    )
    y = HEADER
    if not layout:
        canvas.label(
            WIDTH / 2,
            y + 54,
            tr("No events scheduled"),
            30,
            IVORY,
            face="bold",
            anchor="m",
        )
    for period, rows in layout.items():
        color = PERIOD_COLORS[period]
        section_heading(canvas, tr(period), y, color)
        y += SECTION
        for index, row in enumerate(rows):
            if index:
                y += GAP
            _event(canvas, y, row, color, artwork)
            y += row.height
    return canvas.im.resize((WIDTH, height), RESAMPLE)
