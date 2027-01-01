"""Prepare schedule rotations independently of individual battle records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from hoyo.core.locale import Language
from hoyo.games.hsr.models.calendar import EndgameSchedule, EndgameSchedules, Item

from ...i18n import tr
from ..calendar import countdown, is_locked, periods, rewards_for, utc, validate_window
from ..calendar_modes import MODES, UNKNOWN, Mode
from ..typography import clean_text, fit_two_lines


def artwork_groups(data: EndgameSchedules) -> list[tuple[str, ...]]:
    """Select only reward icons, excluding player rank artwork.

    Args:
        data: Typed HoYoLAB endgame schedule listing.

    Returns:
        Each distinct nonempty URL in a single-entry group.

    Raises:
        ValueError: A time is naive or an interval is invalid.
    """
    utc(data.server_time)
    urls: dict[str, None] = {}
    for schedule in data.schedules:
        validate_window(schedule.time)
        for item in rewards_for(schedule).items:
            if item.icon:
                urls[item.icon] = None
    return [(url,) for url in urls]


@dataclass(frozen=True)
class Progress:
    """Provider label, star ratio and independent extra-star indicator."""

    label: str
    ratio: str
    extra: bool


def clear_progress(schedule: EndgameSchedule, *, language: Language) -> Progress | None:
    """Select clear counts and any separate extra star for this rotation.

    Args:
        schedule: An active or ended rotation.
        language: Language used by the provider for the status label.

    Returns:
        Reported progress, or None when locked or unreported.
    """
    extra = schedule.model_extra or {}
    label = clean_text(extra.get("show_text") or "")
    if is_locked(schedule.status, label, language):
        return None
    ratio = ""
    if schedule.total_progress > 0 and "current_progress" in schedule.model_fields_set:
        ratio = f"{schedule.current_progress}/{schedule.total_progress}"
        if label.replace(" ", "") == ratio:
            label = ""
    star = extra.get("extra_progress") == 1
    return Progress(label, ratio, star) if label or ratio or star else None


@dataclass(frozen=True)
class Rotation:
    """One timed endgame challenge with its localized title and rewards."""

    schedule: EndgameSchedule
    mode: Mode
    title: list[str]
    title_size: float
    countdown: str
    progress: Progress | None
    rewards: tuple[Item, ...]

    @property
    def height(self) -> int:
        """Row height in design pixels, allowing a second title line."""
        return 118 + (len(self.title) - 1) * 27


def _rotation(
    schedule: EndgameSchedule, now: datetime, personal: bool, language: Language
) -> Rotation:
    name = clean_text(schedule.name) or tr("Rotation #{id}", id=schedule.id)
    lines, size = fit_two_lines(name, 482, 26, 21, "bold")
    return Rotation(
        schedule,
        MODES.get(schedule.mode, UNKNOWN),
        lines,
        size,
        countdown(schedule.time, now),
        clear_progress(schedule, language=language)
        if personal and schedule.time.starts_at <= now
        else None,
        rewards_for(schedule).items,
    )


def groups(response: EndgameSchedules, *, personal: bool) -> dict[str, list[Rotation]]:
    """Build rotation rows from the provider's own schedule.

    Args:
        response: Typed HoYoLAB schedule listing.
        personal: Include reported progress for started and unlocked rotations.

    Returns:
        Ongoing, upcoming and ended sections, excluding empty sections.
    """
    now = utc(response.server_time)
    return {
        period: [
            _rotation(schedule, now, personal, response.meta.language)
            for schedule in entries
        ]
        for period, entries in periods(response.schedules, now).items()
    }


@dataclass(frozen=True)
class RewardGroup:
    """One reward strip shared by modes with identical bundles."""

    modes: list[Mode]
    items: tuple[Item, ...]


def reward_groups(rows: list[Rotation]) -> list[RewardGroup]:
    """Share a reward strip across rotations with identical bundles.

    Args:
        rows: All visible rotations in display order.

    Returns:
        Distinct bundles or an empty list when each row needs its own rewards.
    """
    grouped: dict[tuple, RewardGroup] = {}
    by_mode: dict[Mode, tuple] = {}
    for row in rows:
        items = row.rewards
        key = tuple(
            sorted(
                (i.id, i.name, i.icon, i.rarity or 0, i.quantity or 0) for i in items
            )
        )
        if row.mode == UNKNOWN or by_mode.setdefault(row.mode, key) != key:
            return []
        group = grouped.setdefault(key, RewardGroup([], items))
        if row.mode not in group.modes:
            group.modes.append(row.mode)
    return list(grouped.values())
