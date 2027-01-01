"""Pillow renderer for the two benchmark cards. Drawing requires no network."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from PIL import Image, ImageOps

from ...assets_manager import ASSETS, ArtSource, Artwork, open_image
from ...i18n import tr
from ...models.options import CharacterOptions
from ..utils import (
    GOLD,
    INK,
    RESAMPLE,
    RULE,
    SILVER,
    WHITE,
    Box,
    Canvas,
    px,
    width,
)
from ._backdrop import backdrop
from ._equipment import attributes, display, light_cone, relic_summary, relics
from ._layout import _eidolon_row, _identity, _separator
from .utils import Record, _local_stat, stat_icon

if TYPE_CHECKING:
    from hsr_opt import BenchmarkResponse
    from hsr_opt.models.benchmark.response import BenchmarkValues, DamageStep
    from hsr_opt.models.teams import EffectiveTeammate, SelectedTeammateSet


MINT = (164, 241, 211)
MUTED = (191, 194, 216)
EMPTY = "—"
MODES = {"dps": "DPS", "buffer": "BUFFER", "heal": "HEALING", "shield": "SHIELD"}


@dataclass(frozen=True)
class Layout:
    size: tuple[int, int]
    identity: tuple[int, int, int]
    cone: tuple[int, int, int, int]
    team: tuple[int, int, int, int]
    score: tuple[int, int, int, int]
    stats: tuple[int, int, int, int]
    relics: tuple[int, int, int, int]
    distribution: tuple[int, int, int, int] | None = None


HORIZONTAL = Layout(
    (2020, 800), (35, 505, 455),
    (529, 86, 478, 185),
    (529, 297, 478, 295), (529, 618, 478, 152),
    (1060, 25, 340, 745), (1444, 23, 550, 750),
)
# Only this column depends on the action list. Its heading stays on the base layer.
HORIZONTAL_WITH_DISTRIBUTION = replace(
    HORIZONTAL,
    cone=(529, 86, 478, 169),
    team=(529, 278, 478, 132),
    score=(529, 424, 478, 142),
    distribution=(529, 576, 478, 198),
)
VERTICAL = Layout(
    (1080, 1400), (32, 103, 465),
    (40, 424, 456, 183),
    (536, 370, 512, 130), (553, 510, 495, 114),
    (32, 652, 375, 718), (455, 648, 594, 724),
)
PORTRAIT_RULE_Y = 636


@dataclass
class BenchmarkBase:
    image: Image.Image
    layout: Layout
    character: Record
    relic_headers: dict[tuple[int, str], Box]


@dataclass(frozen=True)
class BenchmarkAssets:
    """Prepared, local artwork and optional metadata for a replacement cone."""

    images: Artwork = field(default_factory=dict)
    cone_name: str | None = None
    cone_rarity: int | None = None


def compact_number(value: float) -> str:
    """Keep one decimal for thousands, without switching large combos to millions."""
    if abs(value) >= 1000:
        return f"{value / 1000:.1f}K"
    return f"{value:.1f}".removesuffix(".0")


def output_value(value: float, unit: str) -> str:
    return f"{value:.1%}" if unit == "ratio" else compact_number(value)


def combo_label(metric: str, unit: str) -> str:
    if unit == "damage":
        return tr("Combo DMG")
    if unit == "healing":
        return tr("Combo Heal")
    if unit == "shield":
        return tr("Combo Shield")
    name = {
        "ATK": "ATK",
        "ATK_P": "ATK",
        "CD": "CRIT DMG",
        "CR": "CRIT Rate",
        "BE": "Break Effect",
        "SPD": "SPD",
        "HP": "HP",
        "DEF": "DEF",
        "RES": "Effect RES",
        "EHR": "Effect Hit",
    }.get(metric)
    return tr("{stat} Buff", stat=tr(name)) if name else tr("Combo Buff")


def _stat_number(stat: Record, value: float) -> str:
    if stat["is_percentage"]:
        # Match the SDK's one-decimal flooring, allowing for Float32 noise in deltas.
        return f"{math.floor(round(value * 1000, 3)) / 10:.1f}%"
    if stat["type"] in ("MaxHP", "Attack", "Defence"):
        return f"{value:.2f}"
    return f"{value:.2f}".rstrip("0").rstrip(".")


def combat_stat(stat: Record) -> tuple[str, str | None, str | None]:
    """Ignore negative additions and return a breakdown only for positive change."""
    base, added = stat["base_value"], stat["added_value"]
    if base is not None and added is not None and added < 0:
        return _stat_number(stat, base), None, None
    total = display(stat) if stat["is_percentage"] else _stat_number(stat, stat["value"])
    if base is None or not added or base == stat["value"]:
        return total, None, None
    change = _stat_number(stat, added)
    if change == _stat_number(stat, 0) and total == _stat_number(stat, base):
        return total, None, None
    return total, _stat_number(stat, base), change


def _prepare_base(
    char: Record,
    player: Record,
    artwork: Artwork,
    options: CharacterOptions,
) -> BenchmarkBase:
    """Draw identity, equipment and panels for the one requested orientation."""
    portrait = options.template == 2
    layout = VERTICAL if portrait else HORIZONTAL
    c = backdrop(
        char, artwork, options, size=layout.size, art_bottom=478 if portrait else None,
    )
    _identity(c, player, char, *layout.identity, include_eidolons=False)
    c.heading(layout.cone[0], layout.cone[1] - 42, layout.cone[2], tr("LIGHT CONE"))
    if portrait:
        y = PORTRAIT_RULE_Y
        c.line((32, y, 520, y), RULE)
        c.line((560, y, 1048, y), RULE)
        c.spark(540, y, 11, GOLD, 1.35)
        _separator(c, 431, y + 32, layout.size[1] - 36)
    else:
        _separator(c, 1037, 33, 767)
        _separator(c, 1422, 33, 767)
    headers = relics(c, char, *layout.relics, reserve_scores=True, tighter_spacing=portrait)
    return BenchmarkBase(c.im, layout, char, headers)


def _effective_cone(
    char: Record, result: BenchmarkResponse, assets: BenchmarkAssets
) -> tuple[Record | None, ArtSource | None]:
    used = result.mainCharacterUsed
    original = char.get("light_cone")
    if used.lightConeId is None:
        return None, None
    if original and str(original["id"]) == used.lightConeId:
        return {**original, "superimpose": used.superimposition}, None
    return {
        "name": assets.cone_name or tr("Light Cone {id}", id=used.lightConeId),
        "rarity": assets.cone_rarity,
        "superimpose": used.superimposition,
    }, assets.images.get(used.lightConeIcon or "")


def _draw_main(
    c: Canvas, base: BenchmarkBase, result: BenchmarkResponse, assets: BenchmarkAssets
) -> None:
    char, layout = base.character, base.layout
    eidolon = result.mainCharacterUsed.eidolon
    x, y, w = layout.identity
    active = {
        **char,
        "eidolons_unlocked": eidolon,
        "eidolons": [
            {**item, "unlocked": rank <= eidolon}
            for rank, item in enumerate(char.get("eidolons") or [], 1)
        ],
    }
    _eidolon_row(c, active, x, y + 231, w)
    cone, artwork = _effective_cone(char, result, assets)
    light_cone(c, {"light_cone": cone}, *layout.cone, artwork=artwork)


def _arrow(c: Canvas, x: float, y: float) -> None:
    c.line((x, y + 6, x, y - 5), MINT, 2)
    c.line((x - 4, y - 1, x, y - 5), MINT, 2)
    c.line((x, y - 5, x + 4, y - 1), MINT, 2)


def _stat_path(char: Record, stat: Record, assets: BenchmarkAssets) -> ArtSource | None:
    if stat["type"] == "ElationDamageAddedRatio":
        return ASSETS / "stats" / "IconJoy.webp"
    if local := _local_stat(stat["icon"]):
        return local
    original = (char.get("stats") or {}).get(stat["type"])
    if original and (path := stat_icon(original, assets.images)):
        return path
    return assets.images.get(stat["icon"])


def _stats(
    c: Canvas, char: Record, result: BenchmarkResponse, assets: BenchmarkAssets,
    x: int, y: int, w: int, h: int,
) -> None:
    stats = {key: stat.model_dump() for key, stat in result.combatStats.items()}
    for stat in stats.values():
        # Optional healing and Elation rows should also ignore negative changes.
        if (stat["added_value"] or 0) < 0 and stat["base_value"] is not None:
            stat["value"] = stat["base_value"]
    rows = [(label, stat, combat_stat(stat)) for label, stat in attributes({**char, "stats": stats})]
    c.heading(x, y + 18, w, tr("ATTRIBUTES"))
    top: float = y + 36
    bottom = y + h + 4
    if not rows:
        c.text(x + w / 2, y + h / 2, tr("Unavailable"), 28, SILVER, anchor="m", limit=w - 12)
        return
    # Give changed rows more room while allowing for up to 13 combat attributes.
    weights = [1.36 if base is not None else 1.0 for _, _, (_, base, _) in rows]
    pitch = (bottom - top) / sum(weights)
    for (label, stat, (value, base, added)), weight in zip(rows, weights):
        gap = pitch * weight
        cy = top + gap / 2
        top += gap
        changed = base is not None and added is not None
        icon_size = 30 if pitch < 38 else 34
        c.sprite(_stat_path(char, stat, assets), x + 17, cy, icon_size, tint=WHITE)
        value_size = min(38, gap * (0.69 if changed else 0.76))
        val_w = c.text(
            x + w, cy - (9 if changed else 0), value, value_size,
            GOLD if changed else WHITE, anchor="r", limit=w * 0.38,
        )
        if label == "Energy Regen" and w < 350:
            label = "ERR"
        if label == "Effect Hit Rate" and w < 350:
            label = "Effect Hit"
        label_y = cy - (4 if changed else 0)
        limit = w - val_w - 67 - (15 if changed else 0)
        label_w = c.text(
            x + 46, label_y, tr(label), min(29, pitch * 0.77), WHITE,
            face="regular", limit=limit,
        )
        rule_left = x + 58 + label_w
        if changed:
            _arrow(c, x + 55 + label_w, label_y)
            rule_left += 14
        rule_right = x + w - val_w - 12
        if rule_right - rule_left > 9:
            c.line((rule_left, label_y, rule_right, label_y), (235, 232, 255, 68))
        if base is not None and added is not None:
            size = min(19, pitch * 0.47)
            parts_y = cy + min(17, gap * 0.34)
            tw = c.text(x + w, parts_y, added, size, MINT, anchor="r")
            plus = c.text(x + w - tw - 5, parts_y, "+", size, SILVER, anchor="r")
            c.text(x + w - tw - plus - 10, parts_y, base, size, WHITE, anchor="r", face="regular")


def _team_icon(path: ArtSource, side: int) -> Image.Image:
    """Size portraits and Light Cones by opaque artwork, excluding the WebP glow."""
    art = open_image(path)
    if art is None:
        return Image.new("RGBA", (1, 1))
    bounds = art.getchannel("A").point(lambda a: 255 if a > 96 else 0).getbbox()
    return ImageOps.contain(art.crop(bounds) if bounds else art, (side, side), RESAMPLE)


def _team_tile(
    c: Canvas, path: ArtSource | None, fallback: str, badge: str, cx: float, cy: float,
    side: float, *, accent: tuple[int, ...], badge_height: int,
) -> None:
    r = side / 2
    c.rect((cx - r, cy - r, cx + r, cy + r), (8, 9, 24, 212), 8, (*SILVER, 70))
    if path:
        c.put(_team_icon(path, px(side - 6)), cx, cy)
    else:
        c.text(cx, cy, fallback, 17, SILVER, anchor="m", limit=side - 6)
    if badge:
        bottom = cy + r
        half = badge_height * 0.93
        c.rect(
            (cx - half, bottom, cx + half, bottom + badge_height),
            (*INK, 248), 4, (*accent, 156),
        )
        c.text(cx, bottom + badge_height / 2, badge, badge_height * 0.84, accent, anchor="m")


def _set_icon(
    c: Canvas, selected: SelectedTeammateSet, assets: BenchmarkAssets,
    cx: float, cy: float, side: float,
) -> None:
    if path := assets.images.get(selected.icon):
        c.sprite(path, cx, cy, side)
    else:
        c.text(cx, cy, selected.id, 14, WHITE, anchor="m", limit=side)
    tag = {"oneStack": "×1", "twoStacks": "×2"}.get(selected.state or "", tr("{count}pc", count=selected.pieces))
    c.text(cx, cy + side / 2 + 7, tag, 14, SILVER, anchor="m", shadow=True, limit=side + 4)


def _member(
    c: Canvas, member: EffectiveTeammate, assets: BenchmarkAssets,
    cx: float, top: float, w: float, h: float, *,
    stacked: bool, side: float, reserve_sets: bool,
) -> None:
    # One cover per character/Light Cone pair, with no backing behind the header.
    c.rect(
        (cx - w / 2, top, cx + w / 2, top + h), (12, 12, 31, 160), 10, (*SILVER, 56),
    )
    sets = [s for s in (member.selectedRelicsSet, member.selectedPlanarSet) if s]
    badge_h = 22 if stacked else 20
    cy = top + (h - badge_h) / 2
    if stacked:
        offset = (side + badge_h + 10) / 2
        avatar_y, cone_y = cy - offset, cy + offset
        avatar_x = cone_x = cx - (21 if reserve_sets else 0)
        set_x, set_side, set_pitch = avatar_x + side / 2 + 23, 34, 66
    else:
        offset = (side + (34 if reserve_sets else 7)) / 2
        avatar_x, cone_x = cx - offset, cx + offset
        avatar_y = cone_y = cy
        set_x, set_side, set_pitch = cx, 28, 45

    _team_tile(
        c, assets.images.get(member.icon), member.characterId, f"E{member.eidolon}",
        avatar_x, avatar_y, side, accent=GOLD, badge_height=badge_h,
    )
    rank = member.superimposition
    _team_tile(
        c, assets.images.get(member.lightConeIcon or ""), member.lightConeId or tr("No LC"),
        f"S{rank}" if member.lightConeId and rank is not None else "",
        cone_x, cone_y, side, accent=SILVER, badge_height=badge_h,
    )
    for i, selected in enumerate(sets):
        set_y = top + h / 2 - 7 + (i - (len(sets) - 1) / 2) * set_pitch
        _set_icon(c, selected, assets, set_x, set_y, set_side)


def _team(
    c: Canvas, result: BenchmarkResponse, assets: BenchmarkAssets,
    x: int, y: int, w: int, h: int, *, stacked: bool,
) -> None:
    title = "DEFAULT TEAM" if result.teamMode == "default" else "CUSTOM TEAM"
    c.heading(x, y + 12, w, tr(title))
    members = result.teamUsed
    if not members:
        c.text(x + w / 2, y + h / 2, tr("No teammates reported"), 24, MUTED, anchor="m", limit=w - 12)
        return
    sets = any(m.selectedRelicsSet or m.selectedPlanarSet for m in members)
    gap = 8
    span = (w + gap) / len(members)
    member_w = span - gap
    start = 34 if stacked else 32
    room = h - start
    # Use one size for all six tiles, even on a team with only one selected set.
    if stacked:
        side = min((room - 26) / 2 - 22, member_w - 14 - (42 if sets else 0))
    else:
        side = min(room - 32, (member_w - 12 - (34 if sets else 7)) / 2)
    for i, member in enumerate(members):
        cx = x + i * span + member_w / 2
        _member(
            c, member, assets, cx, y + start, member_w, room,
            stacked=stacked, side=side, reserve_sets=sets,
        )


def _score(c: Canvas, b: BenchmarkValues, x: int, y: int, w: int, h: int) -> None:
    """Three rows in the same icon, label, rule and figure style as combat stats."""
    c.heading(x, y + 12, w, tr(f"{MODES[b.mode]} BENCHMARK"))
    rows = (
        ("rank", tr("Rank"), b.grade or EMPTY),
        ("score", tr("Score"), f"{b.scorePercent:.2f}%" if b.scorePercent is not None else EMPTY),
        ("combo", combo_label(b.metric, b.unit), output_value(b.actualValue, b.unit)),
    )
    pitch = (h - 27) / len(rows)
    side = min(29, pitch * 0.78)
    for i, (icon, label, value) in enumerate(rows):
        cy = y + 27 + (i + 0.5) * pitch
        c.sprite(ASSETS / "extra" / f"{icon}.png", x + 16, cy, side, tint=GOLD)
        lw = c.text(x + 44, cy, label, min(28, pitch * 0.8), WHITE, face="regular", limit=w * 0.46)
        vw = c.text(x + w, cy, value, min(34, pitch * 0.94), GOLD, anchor="r", limit=w * 0.39)
        c.line((x + 56 + lw, cy, x + w - vw - 12, cy), (235, 232, 255, 76))


ACTION_NAMES = {
    "BASIC": "Basic ATK",
    "ULT": "Ultimate",
    "FUA": "Follow-up",
    "DOT": "DoT",
    "MEMO_SKILL": "Memo Skill",
    "MEMO_TALENT": "Memo Talent",
    "SKILL": "Skill",
    "TALENT": "Talent",
    "UNIQUE": "Unique",
    "BREAK": "Break",
    "ELATION_SKILL": "Elation Skill",
    "BUFF": "Buff",
    "NULL": "None",
}
OUTPUT_NAMES = {"damage": "DMG", "healing": "Heal", "shield": "Shield", "buff": "Buff"}
DISTRIBUTION_NAMES = {**OUTPUT_NAMES, "healing": "Healing"}
BAR_ROW_LIMIT = 6


def _action_label(step: DamageStep, mixed: bool) -> str:
    kind = step.actionType
    if step.outputCategory == "healing":
        kind = kind.removesuffix("_HEAL")
    elif step.outputCategory == "shield":
        kind = kind.removesuffix("_SHIELD")
    name = tr(ACTION_NAMES[kind]) if kind in ACTION_NAMES else kind.replace("_", " ").title()
    output = tr(OUTPUT_NAMES[step.outputCategory])
    return f"{name} · {output}" if mixed and name != output else name


def _distribution_value(step: DamageStep, benchmark: BenchmarkValues) -> str:
    if step.outputCategory != "buff":
        return output_value(step.value, step.outputCategory)
    if benchmark.unit in ("flat", "ratio"):
        return output_value(step.value, benchmark.unit)
    # A non-buffer benchmark does not identify a buff step's unit.
    if abs(step.value) < 1:
        return f"{step.value or 0:.4g}"
    return compact_number(step.value)


def _share_bar(
    c: Canvas, x: float, y: float, w: float, share: float | None, text_size: float,
) -> None:
    c.line((x, y, x + w, y), (*SILVER, 56), 4)
    if share is not None and share > 0:
        c.line((x, y, x + w * min(1.0, share / 100), y), GOLD, 4)
    text = f"{share:.1f}%" if share is not None else EMPTY
    c.text(x + w + 75, y, text, text_size, SILVER, anchor="r", limit=65)


def _distribution(
    c: Canvas, result: BenchmarkResponse, x: int, y: int, w: int, h: int,
) -> None:
    """Display every action in order. Short rotations have room for share bars."""
    steps = sorted(result.damageDistribution, key=lambda step: step.actionIndex)
    if not steps:
        return
    categories = {step.outputCategory for step in steps}
    mixed = len(categories) > 1
    title = "OUTPUT" if mixed else DISTRIBUTION_NAMES[steps[0].outputCategory].upper()
    c.heading(x, y + 12, w, tr(f"{title} DISTRIBUTION"))
    top: float = y + 32
    b = result.benchmark
    # Shares describe unpenalized output. The combo row always uses actualValue.
    if b.eligibility in ("penalized", "failedBreakpoint"):
        note = tr("Before breakpoint penalty")
        comparable = {"flat": "buff", "ratio": "buff"}.get(b.unit, b.unit)
        if categories == {comparable} and b.rawOutputValue is not None:
            note = tr("{value} before breakpoint penalty", value=output_value(b.rawOutputValue, b.unit))
        c.text(x + w / 2, top + 1, note, 17, (255, 190, 172), anchor="m", limit=w - 8)
        top += 17

    bars = len(steps) <= BAR_ROW_LIMIT
    if bars:
        columns = 1
    else:
        # Keep the two-column layout for common rotations. Add a third column
        # only when it keeps long rotations legible within the fixed height.
        columns = 2 if len(steps) <= 16 else 3
    rows = math.ceil(len(steps) / columns)
    gap = 26 if columns <= 2 else 16
    cell = (w - gap * (columns - 1)) / columns
    pitch = min(38 if bars else 32, (y + h - top) / rows)
    top += min(9, (y + h - top - rows * pitch) / 2)
    size = min(26 if bars else 23, pitch * 0.87, cell * 0.12)
    labels = [_action_label(step, mixed) for step in steps]
    if bars:
        # Long action names can borrow space from the bars, keeping them aligned.
        longest = max(width(label, size) for label in labels)
        bar_start = min(max(180, 45 + longest), cell - 238)
    for column in range(1, columns):
        divider = x + column * (cell + gap) - gap / 2
        c.line((divider, top, divider, top + rows * pitch), RULE)
    for i, step in enumerate(steps):
        column, row = divmod(i, rows)
        left = x + column * (cell + gap)
        cy = top + (row + 0.5) * pitch
        number = f"{step.actionIndex + 1:02d}"
        value = _distribution_value(step, b)
        indent = min(32, cell * 0.16)
        c.text(left, cy, number, size * 0.84, GOLD, limit=indent - 5)
        vw = c.text(
            left + cell, cy, value, size, GOLD, anchor="r",
            limit=100 if bars else cell * 0.39,
        )
        label_width = bar_start - 45 if bars else cell - indent - vw - 8
        c.text(left + indent, cy, labels[i], size, WHITE, limit=label_width)
        if bars:
            _share_bar(c, left + bar_start, cy, cell - bar_start - 186, step.sharePercent, min(20, size * 0.83))


def _relic_scores(
    c: Canvas, result: BenchmarkResponse, headers: dict[tuple[int, str], Box]
) -> None:
    scores = {(r.type, r.itemId): r for r in result.relicScores}
    for key, box in headers.items():
        score = scores.get(key)
        grade = score.grade if score else None
        value = score.scorePercent if score else None
        relic_summary(c, box, [
            ("Rank", grade or EMPTY),
            ("Score", EMPTY if value is None else f"{value:.1f}%"),
        ])


def draw_benchmark(
    base: BenchmarkBase, result: BenchmarkResponse, assets: BenchmarkAssets | None = None
) -> Canvas:
    """Add the effective build and SDK results to the prepared card."""
    assets = assets or BenchmarkAssets()
    char = base.character
    portrait = base.layout.size == VERTICAL.size
    if base.layout == HORIZONTAL and result.damageDistribution:
        base = replace(base, layout=HORIZONTAL_WITH_DISTRIBUTION)
    c = Canvas(base.image, assets.images)
    layout = base.layout
    _draw_main(c, base, result, assets)
    _team(c, result, assets, *layout.team, stacked=not portrait and layout.distribution is None)
    _score(c, result.benchmark, *layout.score)
    if not portrait and layout.distribution:
        _distribution(c, result, *layout.distribution)
    _stats(c, char, result, assets, *layout.stats)
    _relic_scores(c, result, base.relic_headers)
    return c


def overlay_benchmark(
    base: BenchmarkBase, result: BenchmarkResponse, assets: BenchmarkAssets | None = None
) -> Image.Image:
    """Finish an ordinary benchmark card at its export resolution."""
    c = draw_benchmark(base, result, assets)
    return c.im.resize(base.layout.size, RESAMPLE)
