"""Common event and endgame schedule frame, time strips and reward tiles."""

from __future__ import annotations

from datetime import UTC, datetime

from hoyo.games.hsr.models.calendar import Item
from PIL import Image, ImageDraw

from ..assets_manager import Artwork
from ..fonts import current_language
from ..i18n import date_text, tr
from .art import BLUE, GOLD, IVORY, MUTED, NAVY, RARITIES, chamfer, fade
from .typography import ProfileCanvas, clean_text, fit_two_lines, measure
from .utils import Color, coords, mix, px

WIDTH = 960
MARGIN = 26
PANEL = WIDTH - 2 * MARGIN
HEADER = 115
SECTION = 50
GAP = 8
FOOTER = 51
COUNTDOWN_WIDTH = 228

MINT = (142, 237, 210)
PERIOD_COLORS = {"Ongoing": MINT, "Upcoming": GOLD, "Ended": MUTED}


def _date(value: datetime) -> str:
    value = value.astimezone(UTC)
    return f"{date_text(value)}   {value:%H:%M}"


def schedule_frame(
    c: ProfileCanvas, height: int, title: str, now: datetime, version: str = ""
) -> None:
    """Draw the common title and UTC footer.

    Args:
        c: Canvas for the complete calendar card.
        height: Total height in design pixels.
        title: Localized calendar title.
        now: Provider clock displayed in the footer.
        version: Optional game version if every row shares it.
    """
    chamfer(c, (10, 10, WIDTH - 10, height - 10), (*GOLD, 104), cut=15)
    caption = tr("HONKAI: STAR RAIL")
    if version:
        caption += "   /   " + tr("VERSION {version}", version=version)
    c.label(
        148,
        31,
        caption,
        19,
        GOLD,
        face="bold",
        shadow=True,
        limit=WIDTH - 180,
        min_size=15,
    )
    c.text(
        145,
        74,
        title,
        65 if current_language() == "en" else 54,
        IVORY,
        face="title",
        limit=WIDTH - 180,
        stroke=0.5,
        shadow=True,
    )
    y = height - 30
    span = (
        c.label(
            WIDTH / 2,
            y,
            tr("As of {date} UTC", date=_date(now)),
            21,
            MUTED,
            face="bold",
            anchor="m",
        )
        / 2
    )
    for side in (-1, 1):
        x = WIDTH / 2 + side * (span + 20)
        c.spark(x, y, 6, GOLD)
        c.line(
            (x + 12 * side, y, WIDTH / 2 + side * (WIDTH / 2 - MARGIN), y), (*BLUE, 110)
        )


def section_heading(c: ProfileCanvas, name: str, y: int, color: Color) -> None:
    """Draw a centered divider above a group of rows.

    Args:
        c: Calendar canvas.
        name: Translated group label.
        y: Top of the heading in design pixels.
        color: Accent for this group.
    """
    cy = y + SECTION / 2
    c.rect((MARGIN, y + 3, WIDTH - MARGIN, y + SECTION - 3), (*NAVY, 168))
    span = c.label(WIDTH / 2, cy, name, 29, color, face="bold", anchor="m") / 2
    for sign in (-1, 1):
        x = WIDTH / 2 + sign * (span + 25)
        c.diamond(x, cy, 4.5, color)
        c.line((x, cy, WIDTH / 2 + sign * (PANEL / 2 - 13), cy), (*color, 125))


def schedule_time(
    c: ProfileCanvas,
    start: datetime,
    end: datetime,
    countdown: str,
    color: Color,
    left: int,
    y: int,
    *,
    right: int = PANEL - 17,
) -> None:
    """Draw the UTC interval and optional live countdown.

    Args:
        c: Row canvas.
        start: Inclusive start instant.
        end: Exclusive end instant.
        countdown: Localized countdown for a live or upcoming entry.
        color: Accent for the countdown.
        left: Left edge of the date range.
        y: Vertical center of the date range.
        right: Available right edge after reserving progress space.
    """
    if countdown:
        x = PANEL - COUNTDOWN_WIDTH
        c.polygon(
            [(x, 0), (PANEL, 0), (PANEL, 48), (x - 22, 48)], mix(NAVY, color, 0.14)
        )
        c.line((x - 6, 0, x - 28, 48), (*color, 175), 1.5)
        c.disc(x + 10, 25, 10, None, color, 2)
        c.line((x + 10, 18, x + 10, 25), color, 2)
        c.line((x + 10, 25, x + 16, 28), color, 2)
        c.text(x + 31, 25, countdown, 24, color, face="bold", limit=185)

    first, last = _date(start), _date(end) + " UTC"
    size = 23
    while size > 14 and (
        measure(first, size, "bold") + measure(last, size, "bold") + 70 > right - left
    ):
        size -= 1
    arrow = left + c.label(left, y, first, size, MUTED, face="bold") + 18
    c.line((arrow, y, arrow + 34, y), GOLD, 2)
    c.polygon([(arrow + 23, y - 5), (arrow + 34, y), (arrow + 23, y + 5)], GOLD)
    c.label(arrow + 52, y, last, size, MUTED, face="bold")


def reward_icon(
    tile: ProfileCanvas, item: Item, artwork: Artwork, x: int, y: int, width: int
) -> None:
    """Draw an item in a rarity frame with its reported quantity.

    Args:
        tile: Row or reward strip canvas.
        item: Reward from the SDK.
        artwork: Public images keyed by their exact URL.
        x: Left edge of the item.
        y: Top of the item.
        width: Width in design pixels.
    """
    color = RARITIES.get(item.rarity or 0, MUTED)
    size = coords((width, 82))
    icon = Image.new("RGB", size, mix(NAVY, color, 0.56))
    fade(icon, mix(NAVY, color, 0.14), [(0, 255), (0.82, 48), (1, 0)])
    c = ProfileCanvas(icon)
    numbered = bool(item.quantity and item.quantity > 0)
    height = 57 if numbered else 78
    icon_bytes = artwork.get(item.icon)
    if icon_bytes:
        c.sprite(icon_bytes, width / 2, height / 2 + 1, min(height - 2, width - 6))
    else:
        name = clean_text(item.name) or f"#{item.id}"
        lines, size_text = fit_two_lines(name, width - 6, 17, 13, "bold")
        for i, line in enumerate(lines):
            c.label(
                width / 2,
                height / 2 + (i - (len(lines) - 1) / 2) * size_text,
                line,
                size_text,
                IVORY,
                anchor="m",
                face="bold",
            )
    if numbered:
        c.rect((0, height, width, 82), (*NAVY, 233))
        c.label(
            width / 2,
            68,
            f"{item.quantity:,}",
            23,
            IVORY,
            anchor="m",
            face="bold",
            limit=width - 4,
            min_size=14,
        )
    c.rect((0, 79, width, 82), color)
    mask = Image.new("L", icon.size)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size[0] - 1, size[1] - 1),
        radius=px(14),
        corners=(False, True, False, False),
        fill=255,
    )
    tile.im.paste(icon, coords((x, y)), mask)
