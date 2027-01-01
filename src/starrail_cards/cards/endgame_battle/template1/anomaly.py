"""Anomaly Arbitration, with one boss and the Knights from the exposed period."""

from __future__ import annotations

from math import ceil

from hoyo.games.hsr.enums import Mode
from hoyo.games.hsr.models.endgame import AnomalyPeriodRecord, AnomalyRecords
from PIL import Image, ImageChops, ImageOps

from ....assets_manager import ASSETS, Artwork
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
    open_image,
)
from ...typography import ProfileCanvas, clean_text, fit_two_lines, measure
from ...utils import RESAMPLE, coords, mix, ramp
from .._details import Encounter, encounters
from ..utils import _require_default_run
from ._art import (
    HEADER,
    MARGIN,
    PANEL,
    ROSTER_X,
    SLOT_GAP,
    SLOT_WIDTH,
    STYLES,
    WIDTH,
    avatar,
    battle_star,
    cycles,
    period_header,
    server_date,
)

ACCENT = STYLES[Mode.ANOMALY].accent
ROSE = (255, 160, 189)
BOSS_STAR = ASSETS / "extra/boss_star.png"
BOSS = 137
KNIGHT = 72
ROW = 133
GAP = 11


def _totals(c: ProfileCanvas, record: AnomalyPeriodRecord) -> None:
    c.rect((634, 58, WIDTH - MARGIN, 137), (*NAVY, 209), 6, (*ACCENT, 139))
    for x in (734, 834):
        c.line((x, 72, x, 122), (*ACCENT, 108))
    battle_star(c, 666, 85, 33)
    c.sprite(BOSS_STAR, 766, 85, 35)
    c.label(702, 85, str(record.mob_stars), 33, GOLD, face="bold", anchor="m")
    c.label(802, 85, str(record.boss_stars), 33, ROSE, face="bold", anchor="m")
    c.label(
        884, 85, f"{record.battles:,}", 32, IVORY, face="bold", anchor="m", limit=87
    )
    for i, name in enumerate(("Knights", "Boss", "Battles")):
        c.label(
            684 + i * 100,
            116,
            tr(name),
            20,
            MUTED,
            face="bold",
            anchor="m",
            limit=95,
            min_size=14,
        )


def _result(c: ProfileCanvas, stage: Encounter, y: float) -> None:
    battle = stage.battle
    if not battle:
        c.label(
            PANEL - 21,
            y,
            tr("No record"),
            25,
            MUTED,
            face="bold",
            anchor="r",
            limit=152,
            min_size=16,
        )
        return
    details = stage.details
    result = ""
    if details.get("is_fast"):
        result = tr("Auto-clear")
    elif battle.round_num is not None:
        result = cycles(battle.round_num)
    elif battle.score is not None:
        result = tr("Score {score}", score=f"{battle.score:,}")
    # Borrow the spare space before the stars for long labels such as
    # the Russian auto-clear, keeping the result and the divider together.
    shift = 18 if measure(result, 15, "bold") > 128 else 0
    if (stars := details.get("star_num")) is not None:
        for i in range(3):
            x = PANEL - 256 - shift + i * 35
            if stage.boss:
                c.sprite(BOSS_STAR, x, y, 33, opacity=1 if i < int(stars) else 0.24)
            else:
                battle_star(c, x, y, 29, earned=i < int(stars))
    if result:
        divider = PANEL - 156 - shift
        c.line((divider, y - 15, divider, y + 15), (*MUTED, 115))
        c.label(
            PANEL - 18,
            y,
            result,
            26,
            IVORY,
            face="bold",
            anchor="r",
            limit=128 + shift,
            min_size=15,
        )


def _boss(panel: ProfileCanvas, stage: Encounter, theme: str, art: Artwork) -> None:
    fade(panel.im, (129, 52, 89), [(0, 197), (0.68, 36), (1, 162)], horizontal=True)
    panel.sprite(art.get(theme), PANEL - 140, BOSS / 2, 195, tint=ROSE, opacity=0.12)
    if portrait := open_image(art.get(stage.icon)):
        image = ImageOps.fit(
            portrait, coords((250, BOSS)), RESAMPLE, centering=(0.5, 0.33)
        )
        mask = ramp(image.size, [(0, 255), (0.55, 255), (1, 0)], horizontal=True)
        panel.im.paste(image, (0, 0), ImageChops.multiply(mask, image.getchannel("A")))
    else:
        panel.sprite(
            art.get(theme) or ASSETS / "modes/anomaly-arbitration.png",
            101,
            BOSS / 2,
            91,
            tint=ROSE,
        )
    panel.spark(225, 33, 9, ROSE)
    panel.label(
        245,
        33,
        stage.label.upper(),
        21,
        ROSE,
        face="bold",
        tracking=2,
        limit=375,
        min_size=16,
    )
    lines, size = fit_two_lines(
        clean_text(stage.enemy), 395 if stage.battle else 505, 32, 21, "bold"
    )
    for i, line in enumerate(lines):
        panel.label(
            217,
            86 + (i - (len(lines) - 1) / 2) * size,
            line,
            size,
            IVORY,
            face="bold",
            shadow=True,
        )
    _result(panel, stage, BOSS / 2)


def _knight(panel: ProfileCanvas, stage: Encounter, art: Artwork) -> None:
    h = KNIGHT
    accent = ACCENT if stage.battle else MUTED
    fade(
        panel.im,
        mix(accent, NAVY, 0.38),
        [(0, 106), (0.63, 18), (1, 0)],
        horizontal=True,
    )
    panel.polygon(
        [(0, 0), (253, 0), (226, h), (0, h)],
        mix(IVORY, accent, 0.62) if stage.battle else (83, 93, 118),
    )
    panel.line((260, 0, 233, h), (*accent, 190), 2)
    if path := art.get(stage.icon):
        panel.disc(42, h / 2, 32, TILE_INK, (*IVORY, 160))
        panel.sprite(path, 42, h / 2, 62)
    else:
        panel.spark(42, h / 2, 16, NAVY if stage.battle else IVORY)
    title = clean_text(stage.label)
    lines, size = [title], 28.0
    if measure(title, 19, "bold") > 135:
        # Give unspaced fallback titles a break before the maze ID.
        if " " not in title:
            title = title.replace("#", " #", 1)
        lines, size = fit_two_lines(title, 135, 22, 15, "bold")
    for i, line in enumerate(lines):
        panel.label(
            88,
            h / 2 + (i - (len(lines) - 1) / 2) * (size + 2),
            line,
            size,
            NAVY if stage.battle else IVORY,
            face="bold",
            limit=135,
            min_size=min(size, 19),
        )
    lines, size = fit_two_lines(
        clean_text(stage.enemy), 342 if stage.battle else 456, 25, 18, "bold"
    )
    for i, line in enumerate(lines):
        panel.label(
            265,
            h / 2 + (i - (len(lines) - 1) / 2) * size,
            line,
            size,
            IVORY,
            face="bold",
        )
    _result(panel, stage, h / 2)


def _rows(stage: Encounter) -> int:
    if not stage.battle or stage.details.get("is_fast"):
        return 0
    return max(1, ceil(len(stage.battle.avatars) / 4))


def _stage(
    c: ProfileCanvas, y: int, stage: Encounter, theme: str, art: Artwork
) -> None:
    top = BOSS if stage.boss else KNIGHT
    accent = ROSE if stage.boss else ACCENT
    header = ProfileCanvas(
        Image.new("RGB", coords((PANEL, top)), mix(NAVY, accent, 0.09))
    )
    if stage.boss:
        _boss(header, stage, theme, art)
    else:
        _knight(header, stage, art)
    c.im.paste(header.im, coords((MARGIN, y)), clipped_mask(header.im.size, 8))
    chamfer(c, (MARGIN, y, WIDTH - MARGIN, y + top), (*accent, 141), cut=8)
    if stage.battle is None:
        return
    y += top
    for part in range(_rows(stage)):
        row = ProfileCanvas(
            Image.new("RGB", coords((PANEL, ROW)), mix(TILE_INK, accent, 0.07))
        )
        fade(row.im, accent, [(0, 46), (0.36, 0), (1, 0)], horizontal=True)
        when = stage.when
        bonus = stage.buff
        if bonus:
            left = 18
            if path := art.get(bonus.get("icon") or ""):
                row.sprite(path, 39, 49, 45, tint=GOLD)
                left = 74
            name = clean_text(bonus.get("name_mi18n") or bonus.get("name") or "")
            lines, size = fit_two_lines(name, ROSTER_X - left - 10, 23, 17, "bold")
            for i, line in enumerate(lines):
                row.label(
                    left,
                    49 + (i - (len(lines) - 1) / 2) * size,
                    line,
                    size,
                    GOLD,
                    face="bold",
                )
        else:
            row.label(
                19,
                43 if when else ROW / 2,
                tr("Challenge Time") if when else tr("Lineup"),
                23,
                accent,
                face="bold",
                limit=ROSTER_X - 30,
                min_size=16,
            )
        if when:
            row.label(
                19,
                103 if bonus else 85,
                server_date(when),
                25,
                IVORY,
                face="bold",
                limit=ROSTER_X - 30,
                min_size=17,
            )
        members = stage.battle.avatars[part * 4 : part * 4 + 4]
        if not members:
            row.label(
                ROSTER_X + 10,
                ROW / 2,
                tr("Lineup unavailable"),
                23,
                MUTED,
                face="bold",
                limit=PANEL - ROSTER_X - 24,
                min_size=17,
            )
        for i, member in enumerate(members):
            avatar(
                row, ROSTER_X + i * (SLOT_WIDTH + SLOT_GAP), 5, ROW - 10, member, art
            )
        row.line((0, ROW - 1, PANEL, ROW - 1), (*accent, 103))
        c.im.paste(row.im, coords((MARGIN, y)), clipped_mask(row.im.size, 5))
        y += ROW


@localized
def render(
    data: AnomalyRecords, artwork: Artwork, *, uid: int | str, run_index: int = 0
) -> Image.Image:
    """Draw the first Anomaly Arbitration period and its own battle totals.

    Args:
        data: The SDK's Anomaly Arbitration records.
        artwork: Prepared image bytes keyed by URL.
        uid: Target UID when the response lacks a role.
        run_index: Must be zero for Anomaly Arbitration.

    Returns:
        An RGB card with one panel per reported encounter.

    Raises:
        CardOptionError: A run was specified for Anomaly Arbitration.
    """
    _require_default_run(run_index)
    record = data.records[0] if data.records else None
    stages = encounters(record) if record else []
    period = record.period if record else None
    tag = f"V{period.game_version}" if period and period.game_version else "Current"
    heights = [(BOSS if s.boss else KNIGHT) + ROW * _rows(s) for s in stages]
    height = HEADER + 22 + (sum(heights) + GAP * (len(stages) - 1) if stages else 85)
    c = background(WIDTH, height)
    period_header(
        c,
        Mode.ANOMALY,
        period,
        tag,
        data.role.uid if data.role else uid,
        height,
        nickname=(data.role.nickname or "") if data.role else "",
    )
    if record:
        _totals(c, record)
    if not stages:
        c.label(
            WIDTH / 2,
            HEADER + 42,
            tr("No challenge records available"),
            29,
            IVORY,
            face="bold",
            anchor="m",
            limit=PANEL - 24,
            min_size=19,
        )
    y = HEADER
    theme = (period.model_extra or {}).get("theme_pic_path") if period else None
    for stage, h in zip(stages, heights):
        _stage(c, y, stage, theme or "", artwork)
        y += h + GAP
    return c.im.resize((WIDTH, height), RESAMPLE)
