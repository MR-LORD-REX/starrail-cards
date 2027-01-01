# ruff: noqa: N999  # Keep the established battle mode filename.
"""One Currency Wars archive, including role and bond damage statistics."""

from __future__ import annotations

from datetime import datetime

from hoyo.games.hsr.models.endgame import (
    ArchiveBrief,
    CurrencyWars,
    CurrencyWarsArchive,
    CurrencyWarsRole,
    Lineup,
)
from PIL import Image

from ....assets_manager import ASSETS, Artwork
from ....i18n import date_text, localized, tr
from ...art import (
    GOLD,
    IVORY,
    MUTED,
    NAVY,
    TILE_INK,
    background,
    chamfer,
    clipped_mask,
    disc_image,
    fade,
    open_image,
)
from ...typography import ProfileCanvas, clean_text, fit_two_lines, measure
from ...utils import RESAMPLE, Color, coords, mix
from .._details import CHOICE_GROUPS, Damage, damage_rows, entries
from ..utils import archive_at
from ._art import MARGIN, PANEL, WIDTH, battle_star, emblem, mode_title, portrait_crop

COIN = ASSETS / "extra/cw_coin.png"
ICE = (145, 218, 255)
LILAC = (208, 179, 255)
ROSE = (255, 137, 162)
QUALITY = {"0": MUTED, "1": (122, 231, 179), "2": ICE, "3": LILAC, "4": GOLD, "5": ROSE}
TITLE = 146
STATS = 84
LABEL = 46
GAP = 14
CHART = 494
UNIT_GAP = 6
MAX_UNIT_WIDTH = 126


def _title(
    c: ProfileCanvas,
    run: CurrencyWarsArchive | None,
    art: Artwork,
    uid: int | str | None,
    index: int,
    count: int,
) -> None:
    division = run.brief.division if run else None
    badge = art.get(division.icon) if division else None
    emblem(c, badge or COIN, ICE, tinted=False)
    tag = (
        f"   /   {tr('Archive').upper()}  {index + 1:02} / {count:02}" if count else ""
    )
    c.label(
        167,
        34,
        tr("HONKAI: STAR RAIL") + tag,
        19,
        GOLD,
        face="bold",
        shadow=True,
        limit=486,
        min_size=14,
    )
    mode_title(c, "Currency Wars", 737)
    if uid is not None:
        c.label(
            921,
            35,
            f"UID {uid}",
            22,
            IVORY,
            face="bold",
            anchor="r",
            shadow=True,
            limit=252,
        )
    if not run:
        return
    x: float = 167
    if division:
        name = (division.model_extra or {}).get("name_with_num") or division.name
        if name:
            x += c.label(
                x,
                123,
                clean_text(name),
                28,
                ICE,
                face="bold",
                shadow=True,
                limit=276,
                min_size=19,
            )
    if run.type == "ArchiveTypeNormal":
        if x > 167:
            c.diamond(x + 18, 123, 4, GOLD)
            x += 36
        c.label(
            x,
            123,
            tr("Standard Gambit"),
            23,
            MUTED,
            face="bold",
            shadow=True,
            limit=660 - x,
            min_size=15,
        )
    if when := run.brief.archive_time:
        try:
            moment = datetime.strptime(when, "%Y-%m-%d %H:%M:%S")
            when = f"{date_text(moment, year=True)}   {moment:%H:%M}"
        except ValueError:
            pass
        c.label(
            921,
            123,
            clean_text(when),
            23,
            IVORY,
            face="bold",
            anchor="r",
            limit=249,
            min_size=17,
            shadow=True,
        )


def _stats(c: ProfileCanvas, brief: ArchiveBrief) -> None:
    strip = Image.new("RGB", coords((PANEL, STATS)), (25, 26, 58))
    fade(strip, (81, 67, 123), [(0, 223), (0.51, 42), (1, 100)], horizontal=True)
    bar = ProfileCanvas(strip)
    rank = (
        str(brief.archive_rank).removeprefix("GridFightArchiveRank")
        if brief.archive_rank is not None
        else ""
    )
    bar.polygon([(0, 0), (170, 0), (133, STATS), (0, STATS)], GOLD)
    bar.line((178, 0, 141, STATS), GOLD, 2)
    for x, y in ((21, 22), (126, 61)):
        bar.spark(x, y, 7, (124, 83, 56))
    bar.text(74, 42, rank or "-", 52, NAVY, anchor="m", limit=102, tracking=1)
    for i, (label, value) in enumerate(
        (
            ("Squad HP", brief.remain_hp),
            ("Total Currency", brief.total_coin),
            ("Lineup Value", brief.lineup_coin),
        )
    ):
        x = 294 + i * 246
        if i:
            bar.line((x - 123, 14, x - 123, 70), (*LILAC, 113))
        bar.label(
            x, 21, tr(label), 22, MUTED, face="bold", anchor="m", limit=227, min_size=15
        )
        if value is None:
            bar.label(x, 56, "-", 30, MUTED, anchor="m")
            continue
        size = bar.label(
            x + 22,
            56,
            f"{value:,}",
            36,
            IVORY,
            face="bold",
            anchor="m",
            limit=164,
            min_size=21,
        )
        icon = COIN if i else ASSETS / "stats/IconMaxHP.webp"
        bar.sprite(icon, x - size / 2 - 4, 56, 32, tint=None if i else ROSE)
    c.im.paste(strip, coords((MARGIN, TITLE)), clipped_mask(strip.size, 8))
    chamfer(c, (MARGIN, TITLE, WIDTH - MARGIN, TITLE + STATS), (*LILAC, 135), cut=8)


def _section(
    c: ProfileCanvas, x: int, y: float, width: int, title: str, color: Color
) -> None:
    cy = y + LABEL / 2
    title = tr(title)
    if width <= MAX_UNIT_WIDTH:
        # A single-role column may need all its width for a two-line heading.
        lines, size = fit_two_lines(title, width - 2, 18, 14, "bold")
        for i, line in enumerate(lines):
            c.label(
                x + width / 2,
                cy + (i - (len(lines) - 1) / 2) * (size + 1),
                line,
                size,
                color,
                face="bold",
                anchor="m",
            )
        return
    c.spark(x + 10, cy, 9, color)
    length = c.label(
        x + 30, cy, title, 26, color, face="bold", limit=width - 45, min_size=16
    )
    c.line((x + length + 43, cy, x + width, cy), (*color, 111))


def _unit(
    c: ProfileCanvas, x: int, y: int, w: int, role: CurrencyWarsRole, art: Artwork
) -> None:
    h = round(w * 1.14)
    accent = QUALITY.get(str(role.rarity), MUTED)
    image = Image.new("RGB", coords((w, h)), mix(TILE_INK, accent, 0.48))
    tile = ProfileCanvas(image)
    fade(image, NAVY, [(0, 163), (0.85, 0), (1, 0)])
    if portrait := open_image(art.get(role.icon)):
        face = portrait_crop(portrait, w, h, role.avatar_id)
        image.paste(face, (0, 0), face.getchannel("A"))
    else:
        lines, size = fit_two_lines(clean_text(role.name), w - 6, 19, 14, "bold")
        for i, line in enumerate(lines):
            tile.label(
                w / 2,
                h / 2 + (i - (len(lines) - 1) / 2) * size,
                line,
                size,
                IVORY,
                face="bold",
                anchor="m",
            )
    upgrade = (role.model_extra or {}).get("is_upgrade")
    if role.is_trial:
        trial = tr("Trial")
        tag_width = min(
            w - (32 if upgrade else 8), max(44, measure(trial, 17, "bold") + 8)
        )
        tile.polygon(
            [(0, 0), (tag_width + 8, 0), (tag_width, 22), (0, 22)], (163, 49, 78)
        )
        tile.label(
            tag_width / 2,
            11,
            trial,
            17,
            IVORY,
            face="bold",
            anchor="m",
            limit=tag_width - 4,
            min_size=12,
        )
    if upgrade:
        tile.polygon([(w - 24, 0), (w, 0), (w, 23), (w - 18, 23)], (*NAVY, 224))
        tile.label(w - 10, 11, "+", 22, GOLD, face="bold", anchor="m")
    fade(image, NAVY, [(0, 0), (0.62, 0), (0.85, 182), (1, 255)])
    if role.stars:
        step = min(23, (w - 6) / role.stars)
        for n in range(role.stars):
            battle_star(
                tile, w / 2 + (n - (role.stars - 1) / 2) * step, h - 15, step - 1
            )
    tile.rect((0, h - 3, w, h), accent)
    c.im.paste(image, coords((x, y)), clipped_mask(image.size, 5))
    chamfer(c, (x, y, x + w, y + h), (*accent, 187), cut=5)
    step = w / max(3, len(role.equipment))
    for i, item in enumerate(role.equipment):
        mid = x + w / 2 + (i - (len(role.equipment) - 1) / 2) * step
        top = y + h + 4
        side = step - 2
        c.rect(
            (mid - side / 2, top, mid + side / 2, top + side), NAVY, 3, (*MUTED, 139)
        )
        if path := art.get(item.icon):
            c.sprite(path, mid, top + side / 2, side - 2)
        else:
            c.label(
                mid, top + side / 2, item.name[:1], 16, MUTED, face="bold", anchor="m"
            )


def _unit_width(lineup: Lineup) -> int:
    count = len(lineup.front_roles) + len(lineup.back_roles)
    if count == 0:
        return 0
    divider = GAP if lineup.front_roles and lineup.back_roles else 0
    return min(MAX_UNIT_WIDTH, (PANEL - UNIT_GAP * (count - 1) - divider) // count)


def _formation(c: ProfileCanvas, lineup: Lineup, art: Artwork, width: int) -> None:
    x = MARGIN
    y = TITLE + STATS
    for label, roles, color in (
        ("On-Field", lineup.front_roles, ICE),
        ("Off-Field", lineup.back_roles, LILAC),
    ):
        if not roles:
            continue
        span = len(roles) * (width + UNIT_GAP) - UNIT_GAP
        _section(c, x, y, span, label, color)
        for i, role in enumerate(roles):
            _unit(c, x + (width + UNIT_GAP) * i, y + LABEL, width, role, art)
        x += span + GAP + UNIT_GAP


def _chart(
    c: ProfileCanvas, y: int, w: int, height: int, rows: list[Damage], art: Artwork
) -> None:
    x = MARGIN
    _section(c, x, y, w, "DMG Statistics", GOLD)
    if not rows:
        c.label(
            x + 12,
            y + LABEL + 28,
            tr("No damage recorded"),
            23,
            MUTED,
            face="bold",
            limit=w - 24,
            min_size=16,
        )
        return
    top = y + LABEL
    step = (height - LABEL) / len(rows)
    peak = rows[0].amount or 1
    for i, row in enumerate(rows):
        cy = top + (i + 0.5) * step
        color = LILAC if row.bond else GOLD
        c.rect(
            (x, cy - step / 2 + 1, x + w, cy + step / 2 - 1),
            (*NAVY, 174) if i % 2 else (45, 48, 73, 187),
            4,
        )
        c.disc(x + 35, cy, 25, mix(NAVY, color, 0.24), (*color, 187))
        if portrait := open_image(art.get(row.icon)):
            c.put(disc_image(portrait, 36 if row.bond else 48), x + 35, cy)
        else:
            c.spark(x + 35, cy, 11, color)
        left, right = x + 74, x + w - 15
        value = f"{int(row.amount):,}"
        length = c.label(
            right,
            cy - 8,
            value,
            24,
            color,
            face="bold",
            anchor="r",
            limit=180,
            min_size=18,
        )
        c.label(
            left,
            cy - 8,
            clean_text(row.name),
            24,
            IVORY,
            face="bold",
            limit=right - left - length - 10,
            min_size=16,
        )
        c.rect((left, cy + 10, right, cy + 17), (*MUTED, 42), 3)
        if row.amount:
            size = max(1, float(row.amount / peak) * (right - left))
            c.rect((left, cy + 10, left + size, cy + 17), color, min(3, size / 2))


def _choice(
    c: ProfileCanvas, x: int, y: float, width: int, item: dict, art: Artwork
) -> None:
    accent = QUALITY.get(str(item.get("quality")), GOLD)
    c.disc(x + 25, y, 21, mix(NAVY, accent, 0.18), (*accent, 145))
    if path := art.get(item.get("icon") or ""):
        c.sprite(path, x + 25, y, 32, tint=accent)
    else:
        c.diamond(x + 25, y, 7, accent)
    right = x + width - 9
    if (count := item.get("trait_count")) is not None:
        c.label(right, y, str(count), 25, accent, face="bold", anchor="r")
        right -= 39
    if item.get("role_id") is not None:
        if face := open_image(art.get(item.get("role_icon") or "")):
            c.disc(right - 20, y, 21, NAVY, accent)
            c.put(disc_image(face, 40), right - 20, y)
        else:
            c.label(right, y, f"#{item['role_id']}", 17, MUTED, anchor="r", limit=75)
        right -= 83 if not face else 51
    name = clean_text(item.get("trait_name") or item.get("name") or "")
    lines, size = fit_two_lines(name, right - x - 60, 23, 17, "bold")
    for i, line in enumerate(lines):
        c.label(
            x + 59,
            y + (i - (len(lines) - 1) / 2) * size,
            line,
            size,
            IVORY,
            face="bold",
        )


def _details(
    c: ProfileCanvas,
    y: float,
    height: int,
    groups: list[tuple[str, list[dict]]],
    art: Artwork,
) -> None:
    x = MARGIN + CHART + GAP
    width = PANEL - CHART - GAP
    step = (height - LABEL * len(groups)) / sum(len(items) for _, items in groups)
    for name, items in groups:
        _section(c, x, y, width, name, LILAC)
        y += LABEL
        c.rect((x, y, x + width, y + len(items) * step), (40, 40, 70, 184), 5)
        for i, item in enumerate(items):
            _choice(c, x, y + step / 2, width, item, art)
            y += step
            if i < len(items) - 1:
                c.line((x + 58, y, x + width - 9, y), (*LILAC, 50))


@localized
def render(
    data: CurrencyWars, artwork: Artwork, *, uid: int | str, run_index: int = 0
) -> Image.Image:
    """Draw one Currency Wars archive with the selected run's lineup and economy.

    Args:
        data: The SDK's complete Currency Wars response.
        artwork: Prepared image bytes keyed by URL.
        uid: Target UID absent from the response.
        run_index: Zero-based archive position in provider order.

    Returns:
        An RGB card showing the run or an empty state for an empty archive.

    Raises:
        CardOptionError: The archive position is invalid.
    """
    run = archive_at(data, run_index)
    if run is None:
        height = TITLE + 104
        c = background(WIDTH, height)
        _title(c, run, artwork, uid, run_index, 0)
        text = (
            "No archived runs available"
            if data.brief.unlocked
            else "Currency Wars is locked"
        )
        c.label(
            WIDTH / 2,
            TITLE + 32,
            tr(text),
            29,
            IVORY,
            face="bold",
            anchor="m",
            limit=PANEL - 24,
            min_size=19,
        )
    else:
        lineup = run.lineup
        rows = damage_rows(lineup)
        groups = [
            (title, items)
            for key, title in CHOICE_GROUPS
            if (items := entries(lineup, key))
        ]
        body = max(
            LABEL + max(len(rows), 1) * 62,
            sum(LABEL + len(items) * 49 for _, items in groups),
        )
        width = _unit_width(lineup)
        y = TITLE + STATS
        if width:
            y += LABEL + round(width * 1.14) + round(width / 3) + 10
        height = y + body + 24
        c = background(WIDTH, height)
        _title(c, run, artwork, uid, run_index, len(data.archives))
        _stats(c, run.brief)
        _formation(c, lineup, artwork, width)
        _chart(c, y, CHART if groups else PANEL, body, rows, artwork)
        if groups:
            _details(c, y, body, groups, artwork)
    chamfer(c, (10, 10, WIDTH - 10, height - 10), (*GOLD, 111), cut=15)
    return c.im.resize((WIDTH, height), RESAMPLE)
