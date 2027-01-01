"""Select event rewards and arrange rows without mutating the SDK response."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from hoyo.core.locale import Language
from hoyo.games.hsr.models.calendar import Event, Events, Item

from ...fonts import current_language
from ...i18n import tr
from ..calendar import countdown, is_locked, periods, rewards_for, utc, validate_window
from ..calendar_art import COUNTDOWN_WIDTH, PANEL
from ..typography import clean_text, fit_two_lines, measure, wrap

TEXT_X = 190
SPAN = PANEL - TEXT_X - 18
PER_LINE = 8
PROGRESS_HEIGHT = 38


def artwork_groups(data: Events) -> list[tuple[str, ...]]:
    """Select the public rewards and standalone emblems shown on the card.

    Args:
        data: Typed HoYoLAB event listing.

    Returns:
        Each distinct nonempty URL in a single-entry group.

    Raises:
        ValueError: A time is naive or an interval is invalid.
    """
    utc(data.server_time)
    urls: dict[str, None] = {}
    for event in data.events:
        validate_window(event.time)
        rewards = rewards_for(event)
        if not rewards.featured and rewards.emblem:
            urls[rewards.emblem] = None
        for item in rewards.items:
            if item.icon:
                urls[item.icon] = None
    return [(url,) for url in urls]


@dataclass(frozen=True)
class Progress:
    """Optional personal status, reported counts and completion flag."""

    status: str
    count: tuple[int, int] | None
    complete: bool


@dataclass(frozen=True)
class Row:
    """Text, measurements, rewards and visible progress for one event."""

    event: Event
    title: list[str]
    title_size: float
    countdown: str
    hero: Item | None
    emblem: str
    rewards: tuple[Item, ...]
    details: list[str]
    progress: Progress | None
    detail_spacing: int

    @property
    def rule_y(self) -> int:
        """Vertical position of the line under the event header."""
        return 84 + (len(self.title) - 1) * 33

    @property
    def content_height(self) -> int:
        """Height required for the rewards or explanatory text."""
        lines = (len(self.rewards) + PER_LINE - 1) // PER_LINE
        if lines:
            return lines * 94 + 4
        return max(
            100, (len(self.details) + bool(self.chances)) * self.detail_spacing + 18
        )

    @property
    def chances(self) -> int:
        """Public bonus allowance for multiple drops, independent of progress."""
        extra = self.event.model_extra or {}
        if (extra.get("drop_multiple") or 0) > 1:
            return extra.get("count_value") or 0
        return 0

    @property
    def height(self) -> int:
        """Full height, including optional private progress."""
        return (
            self.rule_y
            + self.content_height
            + (PROGRESS_HEIGHT if self.progress else 0)
        )


def _personal_progress(event: Event, language: Language) -> Progress | None:
    extra = event.model_extra or {}
    status = clean_text(extra.get("show_text") or "")
    if is_locked(event.status, status, language):
        return None
    complete = bool(extra.get("all_finished"))
    count = None
    if event.total_progress > 0 and "current_progress" in event.model_fields_set:
        count = event.current_progress, event.total_progress
    if not status and complete:
        status = tr("Completed")
    if not status and not count:
        return None
    return Progress(status, count, complete)


def _row(
    event: Event,
    now: datetime,
    period: str,
    personal: bool,
    label_version: bool,
    language: Language,
) -> Row:
    extra = event.model_extra or {}
    name = clean_text(event.name) or tr("Event #{id}", id=event.id)
    if label_version and event.version:
        name = f"v{event.version}   {name}"
    limit = SPAN if period == "Ended" else PANEL - COUNTDOWN_WIDTH - TEXT_X - 40
    size: float = 34
    while size > 29 and measure(name, size, "bold") > limit:
        size -= 1
    title, size = fit_two_lines(name, limit, size, 23, "bold")
    remaining = countdown(event.time, now)

    rewards = rewards_for(event)
    hero = rewards.featured
    others = list(rewards.others)
    # Keep distinctive unnumbered rewards prominent and amounts together in the strip.
    if hero and hero.quantity:
        for i, reward in enumerate(others):
            if reward.rarity == 5 and not reward.quantity:
                others.pop(i)
                others.insert(0, hero)
                hero = reward
                break

    details = []
    if not others:
        description = clean_text(extra.get("panel_desc") or "")
        if hero:
            details = wrap(
                hero.name or tr("Item #{id}", id=hero.id), SPAN, 24, "bold", 2
            )
        elif description:
            details = wrap(description, SPAN, 23, "regular", 5)
        elif (extra.get("drop_multiple") or 0) > 1:
            details = [tr("{count}x rewards", count=extra["drop_multiple"])]
        else:
            details = [tr("Rewards not listed")]

    return Row(
        event,
        title,
        size,
        remaining,
        hero,
        rewards.emblem,
        tuple(others),
        details,
        _personal_progress(event, language)
        if personal and period != "Upcoming"
        else None,
        26 if current_language() == "en" else 32,
    )


def groups(response: Events, *, personal: bool) -> dict[str, list[Row]]:
    """Build event rows using the response clock.

    Args:
        response: Typed HoYoLAB event listing.
        personal: Show private status and any explicit progress for unlocked events.

    Returns:
        Rows grouped by ongoing, upcoming and ended periods.
    """
    now = utc(response.server_time)
    mixed = len({event.version for event in response.events}) > 1
    return {
        period: [
            _row(event, now, period, personal, mixed, response.meta.language)
            for event in events
        ]
        for period, events in periods(response.events, now).items()
    }
