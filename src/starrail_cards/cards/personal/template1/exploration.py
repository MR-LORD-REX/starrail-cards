"""Treasure totals by world and a detailed sheet for a selected world's maps."""

from __future__ import annotations

from hoyo.games.hsr.models.progress import ExplorationProgress, WorldProgress
from PIL import Image

from ....assets_manager import Artwork
from ....i18n import localized, tr
from ...art import BLUE, GOLD, IVORY, MUTED, NAVY
from ...typography import ProfileCanvas, clean_text, fit_two_lines, measure
from ...utils import mix
from .._art import (
    HEADER,
    ICE,
    LILAC,
    MARGIN,
    MINT,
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
from ..utils import _world_icons, world_for

GAP = 12
TILE = (PANEL - GAP) // 2
ROW = 173
# Stable accent colours even when the provider changes the order of worlds.
ACCENTS = {
    602: ICE,
    601: (255, 164, 180),
    501: GOLD,
    401: LILAC,
    301: MINT,
    201: (163, 191, 255),
    101: (128, 224, 247),
    999: (255, 186, 135),
}


def _chest(c: ProfileCanvas, x: int, y: int) -> None:
    c.rect((x - 29, y - 22, x + 29, y + 22), GOLD, 6)
    c.rect((x - 23, y - 16, x + 23, y + 16), NAVY, 2)
    for sign in (-1, 1):
        c.line((x + sign * 16, y - 18, x + sign * 16, y + 19), GOLD, 4)
    c.line((x - 27, y - 5, x + 27, y - 5), GOLD, 4)
    c.diamond(x, y - 3, 14, NAVY)
    c.spark(x, y - 3, 12, IVORY)
    c.spark(x + 25, y - 22, 12, NAVY)
    c.spark(x + 25, y - 22, 8, IVORY)


def _summary(c: ProfileCanvas, label: str, current: int, total: int) -> None:
    tile = panel(PANEL, 104, GOLD, 65)
    _chest(tile, 58, 53)
    if measure(label, 25, "bold") <= 430:
        tile.label(114, 41, label, 34, IVORY, face="bold", limit=430, min_size=25)
    else:
        lines, size = fit_two_lines(label, 430, 27, 20, "bold")
        for i, line in enumerate(lines):
            tile.label(114, 24 + 30 * i, line, size, IVORY, face="bold")
    meter(tile, 115, 79, PANEL - 28, current, total, GOLD, 7)
    count(tile, PANEL - 28, 38, current, total, 44, color=GOLD, right=True, limit=238)
    paste(c, tile, MARGIN, HEADER)


def _emblem(world: WorldProgress, artwork: Artwork, *, detail: bool) -> bytes | None:
    for url in _world_icons(world, detail=detail):
        if url in artwork:
            return artwork[url]
    return None


def _world(world: WorldProgress, artwork: Artwork) -> ProfileCanvas:
    accent = ACCENTS.get(world.id, ICE)
    tile = panel(TILE, ROW - GAP, accent, 88)
    cy = (ROW - GAP) / 2
    emblem = _emblem(world, artwork, detail=False)
    symbol(tile, emblem, 77, cy, 134, mix(IVORY, accent, 0.75))
    title = clean_text(world.name) or f"#{world.id}"
    left, right = 157, TILE - 21
    if measure(title, 24, "bold") <= right - left:
        tile.label(
            left, 30, title, 31, IVORY, face="bold", limit=right - left, min_size=24
        )
    else:
        lines, size = fit_two_lines(title, right - left, 24, 19, "bold")
        for i, line in enumerate(lines):
            tile.label(left, 19 + 26 * i, line, size, IVORY, face="bold")
    count(tile, left, 81, world.current, world.total, 40, color=accent, limit=190)
    if world.total > 0 and world.current == world.total:
        check(tile, right - 10, 81, GOLD)
    meter(tile, left, 108, right, world.current, world.total, accent, 5)
    maps = [m for m in world.maps if m.total > 0]
    if maps:
        complete = sum(m.current == m.total for m in maps)
        text = tr(
            "All chests in {complete}/{total} maps", complete=complete, total=len(maps)
        )
        tile.label(
            left, 134, text, 22, MUTED, face="bold", limit=right - left, min_size=13
        )
    return tile


def _overview(data: ExplorationProgress, artwork: Artwork) -> Image.Image:
    if not data.worlds:
        height = HEADER + 123
        c = frame(height, "exploration", "Exploration")
        c.label(
            WIDTH / 2,
            HEADER + 42,
            tr("No world data available"),
            28,
            MUTED,
            anchor="m",
            limit=PANEL,
            min_size=20,
        )
        return finish(c, height)
    top = HEADER + 104 + GAP
    rows = (len(data.worlds) + 1) // 2
    height = top + rows * ROW - GAP + MARGIN
    c = frame(height, "exploration", "Exploration")
    _summary(
        c,
        tr("Unlocked Treasures"),
        sum(w.current for w in data.worlds),
        sum(w.total for w in data.worlds),
    )
    for i, world in enumerate(data.worlds):
        x = MARGIN + (i % 2) * (TILE + GAP)
        if i % 2 == 0 and i + 1 == len(data.worlds):
            x = (WIDTH - TILE) // 2
        paste(c, _world(world, artwork), x, top + (i // 2) * ROW)
    return finish(c, height)


def _details(world: WorldProgress, artwork: Artwork) -> Image.Image:
    rows = []
    for area in world.maps:
        title = clean_text(area.name) or f"#{area.id}"
        lines, size = fit_two_lines(title, PANEL - 218, 30, 23, "bold")
        rows.append((area, lines, size, 59 if len(lines) == 1 else 92))
    y = HEADER + 104 + GAP
    height = y + (sum(row[3] for row in rows) or 90) + MARGIN
    crest = _emblem(world, artwork, detail=True)
    c = frame(height, "exploration", "Unlocked Treasures", crest=crest)
    _summary(c, clean_text(world.name) or f"#{world.id}", world.current, world.total)
    accent = ACCENTS.get(world.id, ICE)
    for i, (area, lines, size, h) in enumerate(rows):
        complete = area.total > 0 and area.current == area.total
        cy = y + h / 2
        left, right = MARGIN + 60, WIDTH - MARGIN - 20
        c.rect(
            (MARGIN, y, WIDTH - MARGIN, y + h - 2), (*BLUE, 36 if i % 2 == 0 else 17)
        )
        if complete:
            check(c, MARGIN + 30, cy, GOLD)
        else:
            c.diamond(MARGIN + 30, cy, 6, accent if area.current > 0 else BLUE)
        for j, line in enumerate(lines):
            c.label(
                left,
                cy + (j - (len(lines) - 1) / 2) * (size + 2),
                line,
                size,
                IVORY,
                face="bold",
            )
        count(
            c,
            right,
            cy,
            area.current,
            area.total,
            32,
            color=GOLD if complete else accent,
            right=True,
            limit=120,
        )
        y += h
    if not rows:
        c.label(
            WIDTH / 2,
            y + 45,
            tr("No map data available"),
            28,
            MUTED,
            anchor="m",
            limit=PANEL,
            min_size=20,
        )
    return finish(c, height)


@localized
def render(
    data: ExplorationProgress,
    artwork: Artwork,
    *,
    world_id: int | None = None,
) -> Image.Image:
    """Draw world totals or the map entries in one selected world.

    Args:
        data: Complete exploration progress from HoYoLAB.
        artwork: Prepared public images keyed by URL.
        world_id: World ID to show in detail. Omit it for the overview.

    Returns:
        An RGB exploration card using the provider's original counts.

    Raises:
        ValueError: The world ID is invalid or absent.
    """
    if world_id is None:
        return _overview(data, artwork)
    return _details(world_for(data, world_id), artwork)
