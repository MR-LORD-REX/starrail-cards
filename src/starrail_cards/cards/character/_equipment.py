"""Light cone, character attributes, relic rows and set bonuses."""

from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from ...assets_manager import ArtSource, open_image
from ...i18n import tr
from ..utils import (
    GOLD,
    INK,
    RESAMPLE,
    RULE,
    SILVER,
    WHITE,
    Box,
    Canvas,
    Color,
    coords,
    mix,
    px,
    ramp,
    split_title,
    width,
)
from .utils import Record, image_url, stat_icon

BASIC_STATS = {
    "MaxHP": "HP",
    "Attack": "ATK",
    "Defence": "DEF",
    "Speed": "SPD",
    "CriticalChance": "CRIT Rate",
    "CriticalDamage": "CRIT DMG",
}
EXTRA_STATS = {
    "BreakDamageAddedRatio": "Break Effect",
    "ElationDamageAddedRatio": "Elation",
    "SPRatio": "Energy Regen",
    "HealRatio": "Healing",
    "StatusProbability": "Effect Hit Rate",
    "StatusResistance": "Effect RES",
}
RARITY = {
    5: GOLD,
    4: (219, 184, 255),
    3: (157, 211, 255),
    2: (148, 231, 215),
    1: SILVER,
}
SLOTS = ("Head", "Hands", "Body", "Feet", "Planar Sphere", "Link Rope")
EFFECTIVE = (255, 215, 115)


def display(stat: Record) -> str:
    """Preserve the provider's floor/percentage rules, including hidden speed decimals."""
    value = stat["formatted_value"]
    if stat["type"] in ("Speed", "SpeedDelta") and "." in value:
        value = value.rstrip("0").rstrip(".")
    return value


def attributes(char: Record) -> list[tuple[str, Record]]:
    stats = char.get("stats") or {}
    rows = [(label, stats[k]) for k, label in BASIC_STATS.items() if k in stats]
    element = char["element"]
    key = element + "AddedRatio"
    if key in stats:
        name = "Lightning" if element == "Thunder" else element
        rows.append((f"{name} DMG", stats[key]))
    for k, label in EXTRA_STATS.items():
        stat = stats.get(k)
        if not stat:
            continue
        if k == "HealRatio" and not stat["value"]:
            continue
        if (
            k == "ElationDamageAddedRatio"
            and char["path"] != "Elation"
            and not stat["value"]
        ):
            continue
        rows.append((label, stat))
    return rows


def _amount(n: float, label: str) -> str:
    value = f"{n:.2f}"
    return value.rstrip("0").rstrip(".") if label == "SPD" else value


def draw_attributes(c: Canvas, char: Record, x: int, y: int, w: int, h: int) -> None:
    rows = attributes(char)
    c.heading(x, y + 21, w, tr("ATTRIBUTES"))
    if not rows:
        c.text(x + w / 2, y + h / 2, tr("Unavailable"), 28, SILVER, anchor="m", limit=w - 12)
        return
    split = {
        label
        for label, stat in rows
        if label in ("HP", "ATK", "DEF", "SPD")
        and stat.get("base_value") is not None
        and stat.get("added_value")
    }
    available = h - 48
    # Reserve room for two lines even on portraits with extra attributes.
    tall = max(58, available / len(rows))
    single = (available - tall * len(split)) / max(1, len(rows) - len(split))
    top: float = y + 48
    for label, stat in rows:
        breakdown = label in split
        gap = tall if breakdown else single
        cy = top + gap / 2
        top += gap
        total = stat.get("value")
        value = display(stat)
        if label in ("HP", "ATK", "DEF") and total is not None:
            value = _amount(total, label)
        main_y = cy - 9 if breakdown else cy
        c.sprite(stat_icon(stat, c.artwork), x + 17, cy, 34, tint=WHITE)
        val_w = c.text(x + w, main_y, value, 38, WHITE, anchor="r", limit=w * 0.41)
        if label == "Energy Regen" and w < 350:
            label = "ERR"
        if label == "Effect Hit Rate" and w < 350:
            label = "Effect Hit"
        caption = tr(label)
        limit = w - val_w - 62
        label_y = cy
        if breakdown:
            base = _amount(stat["base_value"], label)
            bonus = "+" + _amount(stat["added_value"], label)
            # Wide labels with descenders can touch the second line of numbers.
            parts = width(base, 20, "regular") + 6 + width(bonus, 20)
            if 48 + min(limit, width(caption, 29, "regular")) + 6 + parts > w:
                label_y = main_y
        label_w = c.text(
            x + 48, label_y, caption, 29, WHITE, face="regular", limit=limit
        )
        if w - val_w - label_w > 85:
            c.line((x + 59 + label_w, label_y, x + w - val_w - 12, label_y), (235, 232, 255, 73))
        if breakdown:
            n = c.text(x + w, cy + 19, bonus, 20, GOLD, anchor="r")
            c.text(
                x + w - n - 6,
                cy + 19,
                base,
                20,
                SILVER,
                anchor="r",
                face="regular",
            )


def _glass_panel(
    c: Canvas, x: float, y: float, w: int, h: int, color: Color, *, front: bool
) -> None:
    """A translucent, chamfered sheet with a light-catching rim."""
    bevel = h * 0.043
    right, bottom = x + w, y + h
    corners = [
        (x + bevel, y),
        (right - bevel, y),
        (right, y + bevel),
        (right, bottom - bevel),
        (right - bevel, bottom),
        (x + bevel, bottom),
        (x, bottom - bevel),
        (x, y + bevel),
    ]
    c.polygon(corners, (*color, 13 if front else 59))
    rim = [coords(p) for p in (*corners, corners[0])]
    c.draw.line(rim, (*color, 238 if front else 190), width=px(1.5), joint="curve")
    if front:
        shine = mix(color, WHITE, 0.58)
        c.line((x + bevel, y, x + w * 0.51, y), shine, 1)
        c.line((right, bottom - h * 0.33, right, bottom - bevel), shine, 1)
        c.polygon(
            [(x, y + bevel), (x + bevel, y), (x + w * 0.52, y), (x, y + h * 0.31)],
            (*WHITE, 19),
        )


def _cone_art(
    c: Canvas, path: ArtSource, rarity: int, x: int, y: int, w: int, h: int
) -> None:
    tint = {5: (255, 175, 65), 4: (195, 137, 255), 3: (101, 185, 255)}.get(
        rarity, RARITY.get(rarity, SILVER)
    )
    offset = h * 0.045
    _glass_panel(c, x + offset, y + offset, w, h, tint, front=False)
    im = open_image(path)
    if im is not None:
        art = ImageOps.fit(im, coords((w, h)), method=RESAMPLE)
        c.put(art, x + w / 2, y + h / 2)
    c.rect((x, y, x + w, y + h), (0, 0, 0, 0), 2, (*WHITE, 155))
    _glass_panel(c, x - offset, y - offset, w, h, tint, front=True)
    # Enka stacks one outlined, four-point star per rarity level down the left edge.
    star = (255, 205, 56) if rarity == 5 else RARITY.get(rarity, SILVER)
    r = h * 0.049
    for i in range(rarity):
        sx, sy = x + h * 0.032, y + h * (0.053 + i * 0.093)
        points = [
            coords((sx + dx * r, sy + dy * r))
            for dx, dy in (
                (0, -1),
                (0.34, -0.34),
                (1, 0),
                (0.34, 0.34),
                (0, 1),
                (-0.34, 0.34),
                (-1, 0),
                (-0.34, -0.34),
            )
        ]
        c.draw.line([*points, points[0]], INK, width=px(2.5), joint="curve")
        c.draw.polygon(points, star)


def light_cone(
    c: Canvas,
    char: Record,
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    artwork: ArtSource | None = None,
) -> None:
    cone = char.get("light_cone")
    if not cone:
        c.text(x + w / 2, y + h / 2, tr("No Light Cone"), 31, SILVER, anchor="m", limit=w - 12)
        return
    rarity = cone.get("rarity") or 0
    edge = RARITY.get(rarity, SILVER)
    left, span = x, w
    if artwork is None and (url := (cone.get("icon") or {}).get("image")):
        artwork = c.artwork.get(url)
    if artwork is not None:
        aw = round(h * 0.695)
        _cone_art(c, artwork, rarity, x, y, aw, h)
        left, span = x + aw + 24, w - aw - 24
    lines, size = split_title(cone["name"], span, 34)
    for i, line in enumerate(lines):
        c.text(
            left, y + h * 0.22 + (i - (len(lines) - 1) / 2) * size * 1.09, line, size
        )
    by = y + h * 0.582
    level_x = left
    if (rank := cone.get("superimpose")) is not None:
        c.rect((left, by - 16, left + 48, by + 16), edge, 5)
        c.text(left + 24, by, f"S{rank}", 24, INK, anchor="m")
        level_x += 61
    if (level := cone.get("level")) is not None:
        c.text(level_x, by, tr("Lv. {level}", level=level), 26, limit=x + w - level_x)
    stats = cone.get("stats") if cone.get("stats_available", True) else None
    if not stats:
        return
    c.line((left, y + h * 0.738, x + w, y + h * 0.738), RULE)
    for i, stat in enumerate(stats[:3]):
        sx = left + i * span / 3
        c.sprite(stat_icon(stat, c.artwork), sx + 12, y + h * 0.89, 24, tint=SILVER)
        c.text(sx + 30, y + h * 0.89, display(stat), 26, limit=span / 3 - 34)


def _effective_stats(
    stats: list[Record], selected: set[str]
) -> tuple[int, int | None] | None:
    """Count matching substats and all their rolls, including the initial ones."""
    if not selected or not stats:
        return None
    rolls = [stat.get("roll_count") for stat in stats if stat["type"] in selected]
    total = None if None in rolls else sum(n for n in rolls if n is not None)
    return len(rolls), total


@lru_cache(maxsize=32)
def _roll_glow(width: int, upgrades: int) -> Image.Image:
    """A single fine rail with one luminous peak for each upgrade."""
    size = (width, px(13))
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    bottom = size[1] - px(1)
    draw.line((0, bottom, width, bottom), 122, px(1))
    for i in range(upgrades):
        x = round(width * (i + 1) / (upgrades + 1))
        draw.polygon(
            [
                (x - px(4), bottom),
                (x - px(1.5), bottom - px(2)),
                (x, bottom - px(5.5)),
                (x + px(1.5), bottom - px(2)),
                (x + px(4), bottom),
            ],
            255,
        )
    rail = Image.new("RGBA", size, GOLD)
    rail.putalpha(mask)
    glow = Image.new("RGBA", size, (255, 188, 85))
    glow.putalpha(mask.filter(ImageFilter.GaussianBlur(px(2))))
    result = Image.alpha_composite(glow, rail)
    fade = ramp(size, [(0, 0), (0.1, 255), (0.9, 255), (1, 0)], horizontal=True)
    result.putalpha(ImageChops.multiply(fade, result.getchannel("A")))
    return result


def _substat(
    c: Canvas, stat: Record, x: float, y: float, w: float, *, effective: bool
) -> None:
    c.sprite(stat_icon(stat, c.artwork), x + 33, y, 27, tint=WHITE)
    c.text(
        x + 60, y, display(stat), 32, EFFECTIVE if effective else WHITE, limit=w - 70
    )
    rolls = stat.get("roll_count")
    if rolls and rolls > 1:
        c.put(_roll_glow(px(w - 22), rolls - 1), x + w / 2, y + 14)


@lru_cache(maxsize=16)
def _relic_shadow(width: int, height: int) -> Image.Image:
    """Inset dark backing, visible behind the rounded upper edge of each relic."""
    mask = Image.new("L", (width, height))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), px(12), 255)
    panel = Image.new("RGBA", mask.size, (3, 4, 15))
    fade = ramp(mask.size, [(0, 208), (0.22, 200), (0.6, 96), (1, 50)])
    panel.putalpha(ImageChops.multiply(fade, mask))
    return panel


def relic_summary(c: Canvas, box: Box, items: list[tuple[str, str]]) -> None:
    """Share the small strip above the icon and main stat between card variants."""
    left, top, right, bottom = box
    cx, cy = (left + right) / 2, (top + bottom) / 2
    items = [(tr(label), n) for label, n in items]
    lengths = [width(label, 19) + 7 + width(n, 21) for label, n in items]
    # Spend spare space on the separator before shrinking localized ranks.
    gap = min(18, max(7, (right - left - 10 - sum(lengths)) / max(1, len(items) - 1)))
    span = sum(lengths) + gap * (len(items) - 1)
    scale = min(1.0, (right - left - 10) / span)
    x = cx - span * scale / 2
    gap *= scale
    for i, (label, n) in enumerate(items):
        if i:
            c.line((x - gap / 2, cy - 6, x - gap / 2, cy + 6), RULE)
        x += c.text(x, cy, label, 19 * scale, SILVER) + 7 * scale
        x += c.text(x, cy, n, 21 * scale, EFFECTIVE) + gap


def _relic(
    c: Canvas,
    relic: Record | None,
    idx: int,
    x: int,
    y: float,
    w: int,
    h: float,
    selected: set[str],
    *,
    reserve_score: bool,
) -> Box | None:
    center = y + h / 2
    if not relic:
        c.rect((x, y, x + w, y + h), (8, 10, 26, 128), 10, (240, 240, 255, 39))
        length = c.text(x + 24, center, tr(SLOTS[idx]), 26, SILVER, limit=w * 0.53)
        c.text(
            x + w - 24, center, tr("Unequipped"), 24, SILVER, anchor="r",
            face="regular", limit=w - length - 64,
        )
        return None
    color = RARITY[relic["rarity"]]
    left = x + w * 0.395
    stats = relic.get("stats") or []
    summary = None if reserve_score else _effective_stats(stats[1:], selected)
    head = 18 if reserve_score or summary else 0
    backing = _relic_shadow(px(left - x - 16), px(h))
    c.put(backing, (x + left) / 2, center - 4)
    c.rect((x, y, x + w, y + h), (8, 10, 26, 147), 11, (240, 240, 255, 39))
    header = None
    if head:
        header = (x + 8, y - 4, left - 8, y + head)
        c.rect(header, (5, 6, 17, 235), 9)
        if summary:
            count, rolls = summary
            items = [("Eff. stats", str(count))]
            if rolls is not None:
                items.append(("Rolls", str(rolls)))
            relic_summary(c, header, items)
    room = h - head
    cy = center + head / 2
    size = min(room - 4, 92)
    cx = x + 59
    if url := image_url(relic):
        c.sprite(c.artwork.get(url), cx, cy - 1, size)
    c.rect((cx - 3, y + h - 28, cx + 45, y + h - 3), (*INK, 238), 6)
    c.text(cx + 21, y + h - 15, f"+{relic['level']}", 22, color, anchor="m")
    step = min(13, (room - 5) / relic["rarity"])
    for n in range(relic["rarity"]):
        c.spark(x + 11, cy + (n - (relic["rarity"] - 1) / 2) * step, step * 0.46, color)
    main_x = (cx + 46 + left) / 2
    if stats:
        c.sprite(
            stat_icon(stats[0], c.artwork),
            main_x,
            cy - room * 0.22,
            min(31, room * 0.41),
            tint=WHITE,
        )
        c.text(
            main_x,
            cy + room * 0.215,
            display(stats[0]),
            min(35, room * 0.5),
            anchor="m",
            limit=left - cx - 54,
        )
    c.line((left, y + 10, left, y + h - 10), (235, 232, 255, 66))
    col_w = (x + w - left) / 2
    c.line((left + col_w, y + 12, left + col_w, y + h - 12), (235, 232, 255, 40))
    for i, stat in enumerate(stats[1:5]):
        _substat(
            c,
            stat,
            left + col_w * (i % 2),
            center + (i // 2 - 0.5) * h * 0.48 - 3,
            col_w,
            effective=stat["type"] in selected,
        )
    return header if reserve_score else None


def _set_label(
    c: Canvas, groups: list[Record], x: int, cy: float, w: int, label: str, *, pitch: int,
) -> None:
    if not groups:
        c.heading(x, cy, w, tr(label))
        return
    for i, group in enumerate(groups):
        name = group["name"]
        count = tr("{count}pc", count=group["relic_count"])
        sy = cy + (i - (len(groups) - 1) / 2) * pitch
        c.rect((x, sy - 13, x + 53, sy + 13), (*GOLD, 239), 4)
        c.text(x + 26.5, sy - 1, count, 21, INK, anchor="m", limit=47)
        tw = c.text(x + 65, sy, name, 26, GOLD, limit=w - 70)
        if w > tw + 105:
            c.line((x + 79 + tw, sy, x + w - 6, sy))
            c.diamond(x + w - 5, sy, 4)


def relics(
    c: Canvas,
    char: Record,
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    reserve_scores: bool = False,
    tighter_spacing: bool = False,
) -> dict[tuple[int, str], Box]:
    """Draw the equipment and return any reserved headers by slot and item ID."""
    selected = set()
    if char.get("provider") == "hoyolab" and (prefs := char.get("preferred_stats")):
        selected = set(prefs.get("selected") or [])
    equipped = {r["type"]: r for r in char.get("relics") or []}
    groups = (
        char.get("equipped_relic_sets") or [],
        char.get("equipped_planar_sets") or [],
    )
    title, pitch, spacing = (46, 28, 6) if tighter_spacing else (52, 29, 8)
    headers = [title + pitch * max(0, len(sets) - 1) for sets in groups]
    row = (h - sum(headers) - 4 * spacing) / 6
    cy = float(y)
    headers_by_item = {}
    for i, (sets, height) in enumerate(zip(groups, headers)):
        _set_label(
            c,
            sets,
            x,
            cy + height / 2 - (4 if not i else 0),
            w,
            ("RELICS", "PLANAR ORNAMENTS")[i],
            pitch=pitch,
        )
        cy += height
        for index in range(4) if i == 0 else range(4, 6):
            piece = equipped.get(index + 1)
            header = _relic(
                c, piece, index, x, cy, w, row, selected,
                reserve_score=reserve_scores,
            )
            if header and piece:
                headers_by_item[(index + 1, str(piece["id"]))] = header
            cy += row + (0 if index in (3, 5) else spacing)
    return headers_by_item
