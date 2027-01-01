"""Common scheduled layout for Memory of Chaos, Pure Fiction and Shadow."""

from __future__ import annotations

import re
from math import ceil

from hoyo.games.hsr.enums import Mode, Schedule
from hoyo.games.hsr.models.endgame import (
    EndgameRecord,
    Floor,
    Team,
)
from PIL import Image

from ....assets_manager import Artwork
from ....errors import CardOptionError
from ....i18n import localized, tr
from ...art import (
    BLUE,
    GOLD,
    IVORY,
    MUTED,
    NAVY,
    TILE_INK,
    background,
    clipped_mask,
    fade,
)
from ...typography import ProfileCanvas, clean_text, fit_two_lines
from ...utils import RESAMPLE, Color, coords, mix
from ..utils import _require_default_run, bosses, buff, floors, period_for, teams
from ._art import (
    BOSS_HEIGHT,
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
    boss_lineup,
    cycles,
    extra_star,
    period_header,
    server_date,
)

FOOTER = 47
BAR = 49
GAP = 12
EMPTY = 85


def _header(
    c: ProfileCanvas, record: EndgameRecord, uid: str | int | None, height: int
) -> None:
    style = STYLES[record.mode]
    tag = "Current" if record.schedule == Schedule.CURRENT else "Previous"
    period_header(c, record.mode, period_for(record), tag, uid, height)

    c.rect((671, 58, WIDTH - MARGIN, 137), (*NAVY, 202), 6, (*style.accent, 130))
    shift = 0 if record.extra_stars else 21
    battle_star(c, 697 + shift, 97, 36)
    length = c.label(
        725 + shift, 97, str(record.stars), 38, GOLD, face="bold", limit=49
    )
    if record.extra_stars:
        extra_star(c, 725 + length + 22, 97, 38)
    c.line((819, 71, 819, 124), (*style.accent, 135))
    c.label(
        876, 85, f"{record.battles:,}", 32, IVORY, face="bold", anchor="m", limit=89
    )
    c.label(
        876,
        116,
        tr("Battles"),
        20,
        MUTED,
        face="bold",
        anchor="m",
        limit=103,
        min_size=15,
    )

    if not record.best_floor:
        return
    y = height - 27
    footer = tr("Best clear: {floor}", floor=clean_text(record.best_floor))
    half = (
        c.label(
            WIDTH / 2,
            y,
            footer,
            22,
            MUTED,
            face="bold",
            anchor="m",
            limit=720,
            min_size=16,
        )
        / 2
    )
    for sign in (-1, 1):
        x = WIDTH / 2 + sign * (half + 19)
        c.spark(x, y, 6, GOLD)
        c.line((x + sign * 12, y, WIDTH / 2 + sign * PANEL / 2, y), (*BLUE, 123))


def floor_title(floor: Floor, rotation: str, best_floor: str = "") -> str:
    """Remove the repeated period name and preserve localized mode suffixes.

    Args:
        floor: The stage to display.
        rotation: Provider's localized rotation name.
        best_floor: Provider label to help identify the end of the floor number.

    Returns:
        Compact localized stage title.
    """
    title = clean_text(floor.name)
    # The provider appends translated mode names directly to the floor number.
    # Use the matching best-clear label as the boundary, even for "XIIModo".
    best = clean_text(best_floor)
    suffix = ""
    if best and title.startswith(best):
        suffix = title[len(best) :].strip()
        title = best
    rotation = clean_text(rotation)
    if rotation and title.startswith(rotation):
        title = title[len(rotation) :].lstrip(" :•・")
    match = re.fullmatch(r"\(([IVXLCDM]+|\d+)\)\s*(.*)", title)
    if match:
        title = tr("Floor {number}", number=match[1])
        suffix = "   /   ".join(filter(None, (match[2], suffix)))
    elif not suffix and re.search(r"(?<=\d)\s*Starward Mode$", title):
        title = title.removesuffix("Starward Mode").rstrip()
        suffix = "Starward Mode"
    if title and suffix:
        if suffix == "Starward Mode":
            suffix = tr("Starward Mode")
        return f"{title}   /   {suffix}"
    return title or clean_text(floor.name) or tr("Floor #{id}", id=floor.id)


def score(floor: Floor) -> int | None:
    """Total a floor's displayed scores when every team has one.

    Args:
        floor: The stage to total.

    Returns:
        The combined score, or None for incomplete or absent scores.
    """
    total = None
    for _, team in teams(floor):
        if team.score is None:
            return None
        total = (total or 0) + team.score
    return total


def _floor_bar(c: ProfileCanvas, y: int, floor: Floor, mode: Mode, title: str) -> None:
    color = STYLES[mode].accent
    strip = Image.new("RGB", coords((PANEL, BAR)), mix(GOLD, color, 0.46))
    fade(strip, (255, 239, 206), [(0, 255), (0.65, 64), (1, 0)], horizontal=True)
    bar = ProfileCanvas(strip)
    bar.label(
        17,
        25,
        title,
        27,
        NAVY,
        face="bold",
        limit=461,
        min_size=17,
    )
    bar.polygon(
        [(507, 0), (PANEL, 0), (PANEL, BAR), (483, BAR)], mix(NAVY, color, 0.13)
    )
    bar.line((500, 0, 476, BAR), NAVY, 2)
    # Four-star Starward results already include the extra star in the floor count.
    for n in range(3):
        battle_star(bar, 530 + n * 33, 24, 28, earned=n < floor.stars)
    if floor.extra_stars:
        extra_star(bar, 632, 24, 40)
    bar.line((662, 9, 662, BAR - 9), (*color, 124))
    total = score(floor)
    label = ""
    if mode == Mode.MOC and floor.turns is not None:
        label = cycles(floor.turns)
    elif total is not None:
        label = tr("Score {score}", score=f"{total:,}")
    if label:
        bar.label(
            PANEL - 19,
            25,
            label,
            27,
            IVORY,
            face="bold",
            anchor="r",
            limit=216,
            min_size=16,
        )
    c.im.paste(strip, coords((MARGIN, y)), clipped_mask(strip.size, 7))


def _node_info(
    tile: ProfileCanvas,
    team: Team,
    number: int,
    accent: Color,
    h: int,
    artwork: Artwork,
    continuation: bool,
) -> None:
    when = team.challenge_time
    bonus = buff(team)
    scored = team.score is not None
    node = tr("Node {number}", number=number)
    if not scored and not bonus:
        tile.label(
            19,
            h / 2 - 16 if when else h / 2,
            node,
            31,
            accent,
            face="bold",
            limit=ROSTER_X - 30,
            min_size=19,
        )
        if when:
            tile.label(
                19,
                h / 2 + 22,
                server_date(when),
                24,
                IVORY,
                face="bold",
                limit=ROSTER_X - 30,
                min_size=17,
            )
        return
    tile.label(
        17,
        27,
        node,
        24,
        accent,
        face="bold",
        limit=ROSTER_X - (175 if scored else 35),
        min_size=16,
    )
    if scored:
        tile.label(
            ROSTER_X - 18,
            27,
            f"{team.score:,}",
            29,
            IVORY,
            face="bold",
            anchor="r",
            limit=133,
        )
    tile.line((17, 50, ROSTER_X - 17, 50), (*accent, 116))
    if not continuation and when:
        tile.label(
            18,
            h - 20,
            server_date(when),
            20,
            MUTED,
            face="regular",
            limit=ROSTER_X - 30,
            min_size=16,
        )
    if not bonus or continuation:
        return
    path = artwork.get(bonus.get("icon") or "")
    left = 18
    if path:
        tile.disc(39, 84, 23, NAVY, (*accent, 156))
        tile.sprite(path, 39, 84, 36, tint=IVORY)
        left = 72
    name = clean_text(bonus.get("name_mi18n") or bonus.get("name") or "")
    lines, size = fit_two_lines(name, ROSTER_X - left - 12, 22, 17, "bold")
    for i, line in enumerate(lines):
        tile.label(
            left, 83 + (i - (len(lines) - 1) / 2) * size, line, size, GOLD, face="bold"
        )


def _node(
    c: ProfileCanvas,
    y: int,
    team: Team,
    number: int,
    accent: Color,
    h: int,
    artwork: Artwork,
) -> None:
    for part in range(max(1, ceil(len(team.avatars) / 4))):
        image = Image.new("RGB", coords((PANEL, h)), mix(TILE_INK, accent, 0.09))
        fade(image, accent, [(0, 44), (0.34, 0), (1, 0)], horizontal=True)
        tile = ProfileCanvas(image)
        _node_info(tile, team, number, accent, h, artwork, part > 0)
        for i, member in enumerate(team.avatars[part * 4 : part * 4 + 4]):
            avatar(
                tile, ROSTER_X + i * (SLOT_WIDTH + SLOT_GAP), 4, h - 8, member, artwork
            )
        if not team.avatars:
            tile.label(
                ROSTER_X + 12,
                h / 2,
                tr("Lineup unavailable"),
                23,
                MUTED,
                face="bold",
                limit=PANEL - ROSTER_X - 24,
                min_size=17,
            )
        tile.line((0, h - 1, PANEL, h - 1), (*accent, 89))
        c.im.paste(image, coords((MARGIN, y + part * h)), clipped_mask(image.size, 5))


def _node_height(team: Team) -> int:
    return 142 if buff(team) else 119


def _floor_height(floor: Floor) -> int:
    return BAR + (
        sum(_node_height(t) * max(1, ceil(len(t.avatars) / 4)) for _, t in teams(floor))
        or 58
    )


@localized
def render_period(
    data: EndgameRecord,
    artwork: Artwork,
    *,
    uid: int | str,
    mode: Mode,
    run_index: int,
) -> Image.Image:
    """Render the requested scheduled mode with a consistent period selection.

    Args:
        data: The typed SDK record.
        artwork: Prepared image bytes keyed by URL.
        uid: Target UID absent from the record.
        mode: Expected mode for the template.
        run_index: Must be zero for scheduled modes.

    Returns:
        An RGB card showing the selected period.

    Raises:
        CardOptionError: The mode is incorrect or a run was specified.
    """
    _require_default_run(run_index)
    if data.mode != mode:
        raise CardOptionError(f"Expected a {mode.value} battle record.")
    record = data
    selected = period_for(record)
    rotation = selected.name if selected else ""
    encounters = bosses(record)
    stages = floors(record)
    height = (
        HEADER
        + (FOOTER if record.best_floor else 22)
        + (BOSS_HEIGHT if encounters else 0)
    )
    if stages:
        height += sum(_floor_height(f) for f in stages) + GAP * (len(stages) - 1)
    else:
        height += EMPTY
    canvas = background(WIDTH, height)
    _header(canvas, record, uid, height)
    y = HEADER
    if encounters:
        boss_lineup(canvas, y, encounters, artwork)
        y += BOSS_HEIGHT
    if not stages:
        label = (
            "No battles recorded"
            if record.has_data is False or not record.battles
            else "No floor details available"
        )
        canvas.label(
            WIDTH / 2,
            y + EMPTY / 2,
            tr(label),
            31,
            IVORY,
            face="bold",
            anchor="m",
            limit=PANEL - 24,
            min_size=20,
        )
    for stage in stages:
        best = record.best_floor if stage.id == record.best_floor_id else ""
        _floor_bar(canvas, y, stage, record.mode, floor_title(stage, rotation, best))
        y += BAR
        nodes = list(teams(stage))
        if not nodes:
            canvas.label(
                WIDTH / 2,
                y + 29,
                tr("Lineup unavailable"),
                23,
                MUTED,
                face="bold",
                anchor="m",
            )
            y += 58
        for number, team in nodes:
            h = _node_height(team)
            _node(canvas, y, team, number, STYLES[record.mode].accent, h, artwork)
            y += h * max(1, ceil(len(team.avatars) / 4))
        y += GAP
    return canvas.im.resize((WIDTH, height), RESAMPLE)
