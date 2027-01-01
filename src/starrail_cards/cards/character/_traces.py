"""Landscape path trees and compact portrait trace branches."""

from __future__ import annotations

from itertools import pairwise

from ...assets_manager import ASSETS
from ..utils import INK, SILVER, WHITE, Canvas, Point, coords, px, width
from ._paths import TREES, Tree
from .utils import Record, image_url, stat_icon, traces


def _nodes(char: Record) -> dict[int, Record]:
    # Use anchor numbers. HoYoLAB groups stats by type and Enka can omit locked nodes.
    return {
        int(t["anchor"].removeprefix("Point")): t
        for t in traces(char)
        if t.get("anchor")
    }


def _portrait_rows(path: str) -> tuple[tuple[int, ...], ...]:
    """Stat anchors for the technique and three major abilities, nearest first."""
    if path in ("Mage", "Priest", "Warlock"):
        return (9, 18), (10, 11, 12), (13, 14, 15), (16, 17)
    if path == "Shaman":
        return (9, 12, 15), (10, 11), (13, 14), (16, 17, 18)
    if path == "Memory":
        return (11, 12, 16), (9, 10), (17, 18), (13, 14, 15)
    if path == "Elation":
        return (9, 10), (11, 12), (13, 14, 15), (16, 17, 18)
    return (9,), (10, 11, 12), (13, 14, 15), (16, 17, 18)


def portrait_tree(c: Canvas, char: Record, right: int, y: int) -> None:
    """Align the skill column to the right margin, leaving the central art open."""
    nodes = _nodes(char)
    extras = sorted(n for n, t in nodes.items() if n > 5 and t["type"] in (2, 4))
    skill_x = right - 26
    step = 63
    for row, point in enumerate(extras, start=-len(extras)):
        _skill(c, nodes[point], (skill_x, y + step * row), 24, point, compact=True)
    major_x = skill_x - 68
    for row, stats in enumerate(_portrait_rows(char["path"])):
        cy = y + step * row
        _skill(c, nodes.get(row + 1), (skill_x, cy), 24, row + 1, compact=True)
        _bonus(c, nodes.get(row + 5), (major_x, cy), 19, True)
        end = major_x - 29
        for i, point in enumerate(stats):
            cx = major_x - 61 - 52 * i
            c.line((cx + 19, cy, end, cy), (*WHITE, 225), 2)
            _bonus(c, nodes.get(point), (cx, cy), 16, False)
            end = cx - 19


def _skill(
    c: Canvas,
    trace: Record | None,
    p: Point,
    r: float,
    point: int,
    *,
    compact: bool = False,
) -> None:
    x, y = p
    active = trace and trace.get("level") and trace.get("is_activated") is not False
    gold = (255, 223, 169)
    color = {22: (255, 145, 122), 19: (216, 184, 255), 20: (216, 184, 255)}.get(
        point, gold
    )
    c.disc(x, y, r + 2, (12, 14, 29, 246), (8, 11, 22, 210), 1)
    c.disc(x, y, r, (23, 28, 48), (*color, 185) if active else (*SILVER, 85), 1.6)
    if not trace:
        return
    if url := image_url(trace):
        c.sprite(
            c.artwork.get(url), x, y, 1.61 * r, tint=color, opacity=1 if active else 0.4
        )
    if trace.get("level") is None or trace.get("is_activated") is False:
        return
    label = str(trace["level"])
    fg = (142, 226, 255) if trace.get("boosted") else WHITE
    if compact:
        bx, by = x - 16, y + 17
        c.disc(bx, by, 13, (5, 7, 18, 245), (*color, 155))
        c.text(bx, by, label, 19, fg, anchor="m")
        return
    if trace.get("max_level"):
        label += f"/{trace['max_level']}"
    size = 20 if r >= 20 else 18
    half = width(label, size) / 2 + 6
    cy = y + r + size * 0.5
    c.rect(
        (x - half, cy - size * 0.57, x + half, cy + size * 0.57),
        (5, 7, 18, 225),
        size * 0.49,
    )
    c.text(x, cy, label, size, fg, anchor="m")


def _bonus(
    c: Canvas,
    trace: Record | None,
    p: Point,
    r: float,
    major: bool,
) -> None:
    x, y = p
    active = trace and trace.get("level") and trace.get("is_activated") is not False
    fg, bg = (INK, WHITE) if active else ((173, 176, 198), (49, 49, 76))
    if major:
        # Open rim and orbiting bead used by the game's major trace markers.
        outer = r * 1.34
        c.disc(x, y, r + 2, (93, 118, 172) if active else INK)
        c.draw.arc(
            coords((x - outer, y - outer, x + outer, y + outer)),
            0,
            264,
            fill=bg if active else SILVER,
            width=px(2.2),
        )
        c.line((x + r, y, x + outer, y), bg, 2)
        c.disc(x + 1, y - outer + 1, 2.3, bg if active else SILVER)
    c.disc(x, y, r, bg, None if active else (*SILVER, 130))
    if trace and (url := image_url(trace)):
        path = c.artwork.get(url) if major else stat_icon(trace, c.artwork)
        scale = 1.60 if major else 1.35
        c.sprite(path, x, y, r * scale, tint=fg)
    else:
        c.line((x - r * 0.42, y, x + r * 0.42, y), fg, 1.5)


def _branch(c: Canvas, points: list[Point]) -> None:
    """Interpolate a smooth line through the nodes of one branch."""
    line = []
    for j, (a, b) in enumerate(pairwise(points)):
        before = points[max(0, j - 1)]
        after = points[min(len(points) - 1, j + 2)]
        for i in range(17):
            t = i / 16
            # Cubic Hermite interpolation with tangents from adjacent anchors.
            position = tuple(
                a[k]
                + (b[k] - a[k]) * t * t * (3 - 2 * t)
                + 0.5
                * t
                * (1 - t)
                * ((1 - t) * (b[k] - before[k]) - t * (after[k] - a[k]))
                for k in (0, 1)
            )
            line.append(coords(position))
    c.draw.line(line, (243, 246, 255, 225), width=px(1.6), joint="curve")


def _positions(
    layout: Tree, x: int, y: int, w: int, h: int, r: float
) -> dict[int, Point]:
    """Fit the tree including the peripheral rings and current/max skill labels."""
    top = min(py for _, py in layout.positions.values())
    bottom = max(py for _, py in layout.positions.values())
    extent = max(abs(px_) for px_, _ in layout.positions.values())
    # Erudition's technique has a level badge below the last row.
    padding = r * 1.38
    tail = r + 23 if layout.positions[5][1] == bottom else padding
    dy = (h - padding - tail) / (bottom - top)
    dx = min((w - 2 * padding) / (2 * extent), dy * 1.32)
    return {
        n: (x + w / 2 + sx * dx, y + padding + (sy - top) * dy)
        for n, (sx, sy) in layout.positions.items()
    }


def tree(c: Canvas, char: Record, x: int, y: int, w: int, h: int) -> None:
    """Draw the native landscape path shape. Positions survive missing traces."""
    path = char["path"]
    layout = TREES[path]
    nodes = _nodes(char)
    r = 21 if h >= 365 else 17
    locations = _positions(layout, x, y, w, h, r)
    c.sprite(
        ASSETS / "paths" / (path.lower() + ".webp"),
        x + w / 2,
        y + h / 2,
        min(w * 0.93, h * 0.94),
        opacity=0.31,
    )
    for branch in layout.branches:
        _branch(c, [locations[i] for i in branch])
    if path == "Priest":
        # The bottom branch forks midway between the two independent stat nodes.
        cx = locations[5][0]
        fork = (cx, locations[9][1] - 6)
        _branch(c, [locations[5], fork])
        _branch(c, [locations[9], fork, locations[18]])
    for number, pos in locations.items():
        trace = nodes.get(number)
        if number <= 5 or number >= 19:
            _skill(c, trace, pos, r, number)
        else:
            major = number <= 8
            _bonus(c, trace, pos, r * (0.94 if major else 0.71), major)
