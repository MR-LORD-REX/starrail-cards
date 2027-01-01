"""Select the same period, stages and artwork for each battle card."""

from __future__ import annotations

from collections.abc import Iterator

from hoyo.games.hsr.enums import Mode, Schedule
from hoyo.games.hsr.models.endgame import (
    AnomalyRecords,
    CurrencyWars,
    CurrencyWarsArchive,
    EndgameRecord,
    Floor,
    RecordPeriod,
    Team,
)

from ...errors import CardOptionError
from ._details import CHOICE_GROUPS, encounters, entries

BattleRecord = EndgameRecord | AnomalyRecords | CurrencyWars


def period_for(record: EndgameRecord) -> RecordPeriod | None:
    """Resolve a selected schedule with priority given to explicit period IDs.

    Args:
        record: The current or previous record selected by the SDK.

    Returns:
        The matching period or None if the provider omitted it.
    """
    if record.schedule_id:
        return next((p for p in record.periods if p.id == record.schedule_id), None)
    # PF and Shadow normally supply only a schedule selector, not a period ID.
    previous = record.schedule == Schedule.PREVIOUS
    for period in record.periods:
        status = period.status.casefold()
        if status in ({"end", "ended"} if previous else {"running", "new"}):
            return period
    index = 1 if previous else 0
    if len(record.periods) > index:
        period = record.periods[index]
        if period.status.casefold() not in {"running", "new", "end", "ended"}:
            return period
    return None


def bosses(record: EndgameRecord) -> list[tuple[int, dict]]:
    """List Shadow bosses for the selected period.

    Args:
        record: A scheduled mode record, including unplayed rotations.

    Returns:
        One-based node numbers with their provider boss dictionaries.
    """
    if record.mode != Mode.SHADOW or not (period := period_for(record)):
        return []
    info = period.model_extra or {}
    return [
        (i, boss)
        for i, key in enumerate(("upper_boss", "lower_boss", "tierce_boss"), 1)
        if isinstance((boss := info.get(key)), dict) and boss
    ]


def teams(floor: Floor) -> Iterator[tuple[int, Team]]:
    """Iterate reported nodes, preserving third teams and scores of zero.

    Args:
        floor: A floor or stage with optional team data.

    Yields:
        The one-based node number and its team.
    """
    for number, team in enumerate((floor.team_1, floor.team_2, floor.team_3), 1):
        if team is not None and (
            team.avatars or team.score is not None or team.challenge_time or buff(team)
        ):
            yield number, team


def buff(team: Team) -> dict:
    """Read a team bonus retained by the SDK.

    Args:
        team: A single node's team.

    Returns:
        The bonus dictionary, or an empty dictionary if unavailable.
    """
    value = (team.model_extra or {}).get("buff")
    return value if isinstance(value, dict) else {}


def floors(record: EndgameRecord) -> list[Floor]:
    """Collect manually played floors and any separately reported best clear.

    Args:
        record: A scheduled mode record.

    Returns:
        Displayable floors in provider order, without duplicate best clears.
    """
    if record.has_data is False:
        return []
    details = list(record.floors)
    best = record.best_floor_detail
    if best and all(f.id != best.id for f in details):
        details.insert(0, best)
    result = []
    for floor in details:
        flags = floor.model_extra or {}
        if flags.get("is_fast") or (
            record.mode == Mode.MOC and flags.get("is_chaos") is False
        ):
            continue
        result.append(floor)
    return result


def archive_at(data: CurrencyWars, run_index: int) -> CurrencyWarsArchive | None:
    """Select one Currency Wars run in the original archive order.

    Args:
        data: Complete Currency Wars response.
        run_index: Zero-based archive position.

    Returns:
        The requested run, or None for position zero in an empty archive.

    Raises:
        CardOptionError: The index is not an integer or is unavailable.
    """
    if type(run_index) is not int or run_index < 0:
        raise CardOptionError("run_index must be a nonnegative integer.")
    if not data.archives and run_index == 0:
        return None
    if run_index >= len(data.archives):
        raise CardOptionError(
            f"run_index {run_index} is unavailable ({len(data.archives)} runs, zero-based)."
        )
    return data.archives[run_index]


def _require_default_run(run_index: int) -> None:
    if type(run_index) is not int or run_index != 0:
        raise CardOptionError("Only Currency Wars supports run selection.")


def _icon_urls(data: BattleRecord, run_index: int) -> Iterator[str | None]:
    if isinstance(data, CurrencyWars):
        run = archive_at(data, run_index)
        if run is None:
            return
        if run.brief.division:
            yield run.brief.division.icon
        lineup = run.lineup
        for role in (*lineup.front_roles, *lineup.back_roles):
            yield role.icon
            yield from (item.icon for item in role.equipment)
        for key, _ in CHOICE_GROUPS:
            for item in entries(lineup, key):
                yield item.get("icon")
                if item.get("role_id") is not None:
                    yield item.get("role_icon")
        return

    _require_default_run(run_index)
    if isinstance(data, AnomalyRecords):
        if not data.records:
            return
        current = data.records[0]
        for stage in encounters(current):
            yield stage.icon
            if stage.boss:
                yield (current.period.model_extra or {}).get("theme_pic_path")
            if stage.battle and not stage.details.get("is_fast"):
                yield stage.buff.get("icon")
                yield from (a.icon for a in stage.battle.avatars)
        return

    for _, boss in bosses(data):
        yield boss.get("icon")
    for floor in floors(data):
        for _, team in teams(floor):
            yield buff(team).get("icon")
            yield from (a.icon for a in team.avatars)


def artwork_groups(data: BattleRecord, *, run_index: int = 0) -> list[tuple[str, ...]]:
    """Collect distinct artwork requests for visible battle details.

    Args:
        data: SDK record for the target battle mode.
        run_index: Zero-based archive position for Currency Wars, zero otherwise.

    Returns:
        Ordered groups of candidate image URLs. Each battle icon has one source.

    Raises:
        CardOptionError: The selected archive position is invalid.
    """
    urls = dict.fromkeys(
        url
        for url in _icon_urls(data, run_index)
        if isinstance(url, str) and url.strip()
    )
    return [(url,) for url in urls]
