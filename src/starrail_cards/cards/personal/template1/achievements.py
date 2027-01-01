"""Medal totals and one progress row for each HoYoLAB achievement series."""

from __future__ import annotations

from hoyo.games.hsr.models.progress import AchievementProgress
from PIL import Image

from ....assets_manager import ASSETS, ArtSource, Artwork
from ....i18n import localized, tr
from ...art import GOLD, IVORY, MUTED, NAVY
from ...typography import ProfileCanvas, clean_text, fit_two_lines
from ...utils import Color
from .._art import (
    HEADER,
    ICE,
    MARGIN,
    PANEL,
    WIDTH,
    check,
    count,
    finish,
    frame,
    meter,
    panel,
    paste,
    symbol,
)
from ..utils import _icon_url

BRONZE = (240, 168, 122)
SILVER = (211, 215, 248)


def _medals(c: ProfileCanvas, data: AchievementProgress) -> None:
    tile = panel(PANEL, 104, GOLD, 61)
    total = data.gold + data.silver + data.bronze
    span = tile.text(25, 52, f"{total:,}", 59, GOLD, limit=126)
    tile.label(
        42 + span,
        55,
        tr("Unlocked"),
        27,
        IVORY,
        face="bold",
        limit=249 - span,
        min_size=15,
    )
    tile.polygon([(314, 0), (324, 0), (289, 104), (279, 104)], (*GOLD, 42))
    tile.line((328, 0, 293, 104), (*GOLD, 142), 1.5)
    for i, (name, value, color) in enumerate(
        (
            ("Gold", data.gold, GOLD),
            ("Silver", data.silver, SILVER),
            ("Bronze", data.bronze, BRONZE),
        )
    ):
        x = 369 + i * 168
        icon = ASSETS / "achievements" / f"{name.lower()}.png"
        symbol(tile, icon, x, 53, 68, color, tint=False)
        tile.label(x + 43, 32, tr(name), 22, color, face="bold", limit=84, min_size=15)
        tile.text(x + 43, 69, f"{value:,}", 40, IVORY, limit=84)
    paste(c, tile, MARGIN, HEADER)


def _series_icon(
    tile: ProfileCanvas, x: int, y: int, icon: ArtSource | None, color: Color
) -> None:
    tile.disc(x, y, 34, (*NAVY, 140), (*color, 74))
    tile.diamond(x - 34, y, 3, color)
    tile.diamond(x + 34, y, 3, color)
    symbol(tile, icon, x, y, 55, color)


@localized
def render(data: AchievementProgress, artwork: Artwork) -> Image.Image:
    """Draw medal totals and progress for each achievement series.

    Args:
        data: Owner achievement progress in provider order.
        artwork: Prepared series images keyed by URL.

    Returns:
        An RGB achievement card. Medals and series retain their own totals.
    """
    rows = []
    for group in data.categories:
        title = clean_text(group.name) or f"#{group.id}"
        lines, size = fit_two_lines(title, 522, 32, 24, "bold")
        rows.append((group, lines, size, 85 if len(lines) == 1 else 116))
    top = HEADER + 117
    height = top + (sum(row[3] for row in rows) or 94) + MARGIN
    c = frame(height, "achievements", "Achievements")
    _medals(c, data)
    y = top
    for group, lines, size, h in rows:
        complete = group.total > 0 and group.current == group.total
        color = GOLD if complete else ICE
        tile = panel(PANEL, h - 4, color, 52 if complete else 36)
        cy = (h - 4) // 2
        _series_icon(
            tile, 52, cy, artwork.get(_icon_url(group)), GOLD if complete else IVORY
        )
        for i, line in enumerate(lines):
            tile.label(
                108,
                cy - 9 + (i - (len(lines) - 1) / 2) * (size + 2),
                line,
                size,
                IVORY,
                face="bold",
            )
        if complete:
            check(tile, PANEL - 188, cy - 9, GOLD)
        count(
            tile,
            PANEL - 23,
            cy - 10,
            group.current,
            group.total,
            35,
            color=color,
            right=True,
            limit=146,
        )
        meter(tile, 109, h - 21, PANEL - 24, group.current, group.total, color, 5)
        paste(c, tile, MARGIN, y, 7)
        y += h
    if not rows:
        c.label(
            WIDTH / 2,
            y + 47,
            tr("No achievement series available"),
            28,
            MUTED,
            anchor="m",
            limit=PANEL,
            min_size=20,
        )
    return finish(c, height)
