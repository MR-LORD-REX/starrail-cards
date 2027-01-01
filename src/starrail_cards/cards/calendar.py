"""Calendar rules shared across the three HoYoLAB schedule layouts."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TypeVar

from hoyo.core.locale import Language
from hoyo.games.hsr.models.calendar import EndgameSchedule, Event, Item, TimeWindow

from ..i18n import catalog, duration_text, tr

_Activity = TypeVar("_Activity", Event, EndgameSchedule)


def utc(value: datetime) -> datetime:
    """Return a timezone-aware calendar instant in UTC.

    Args:
        value: A provider timestamp or the caller's reference time.

    Returns:
        The same instant expressed in UTC.

    Raises:
        ValueError: The supplied timestamp has no timezone.
    """
    if value.utcoffset() is None:
        raise ValueError("Calendar timestamps must include a timezone.")
    return value.astimezone(UTC)


def validate_window(window: TimeWindow) -> None:
    """Check both bounds of a provider time window.

    Args:
        window: Start and end of one banner, event or rotation.

    Raises:
        ValueError: A timestamp is naive, or the interval is empty or reversed.
    """
    if utc(window.ends_at) <= utc(window.starts_at):
        raise ValueError("A calendar entry must end after it starts.")


def periods(entries: Iterable[_Activity], now: datetime) -> dict[str, list[_Activity]]:
    """Order activities by the next schedule change on the provider clock.

    Args:
        entries: Events or endgame rotations. Each must have an aware time window.
        now: Current provider time.

    Returns:
        Nonempty sections in display order. Starts are inclusive and ends exclusive.
    """
    clock = utc(now)
    result: dict[str, list[_Activity]] = {"Ongoing": [], "Upcoming": [], "Ended": []}
    for entry in entries:
        validate_window(entry.time)
        if clock < entry.time.starts_at:
            result["Upcoming"].append(entry)
        elif clock < entry.time.ends_at:
            result["Ongoing"].append(entry)
        else:
            result["Ended"].append(entry)

    def order(entry: _Activity, *, future: bool = False) -> tuple[datetime, str, int]:
        time = entry.time.starts_at if future else entry.time.ends_at
        # Break ties independently of any account-specific progress ordering.
        mode = entry.mode if isinstance(entry, EndgameSchedule) else ""
        return utc(time), mode, entry.id

    result["Ongoing"].sort(key=order)
    result["Upcoming"].sort(key=lambda entry: order(entry, future=True))
    result["Ended"].sort(key=order, reverse=True)
    return {name: rows for name, rows in result.items() if rows}


def countdown(window: TimeWindow, now: datetime) -> str:
    """Format time until a schedule begins or ends.

    Args:
        window: Time interval of the event or endgame rotation.
        now: Current provider time.

    Returns:
        A localized countdown, or an empty string for an ended entry.
    """
    if now < window.starts_at:
        return tr(
            "Starts in {duration}",
            duration=duration_text((window.starts_at - now).total_seconds()),
        )
    if now < window.ends_at:
        return tr(
            "Ends in {duration}",
            duration=duration_text((window.ends_at - now).total_seconds()),
        )
    return ""


def is_locked(status: str, label: str, language: Language) -> bool:
    """Check the exact lock label in the response language.

    Args:
        status: Provider status code.
        label: Unmodified provider display text, aside from whitespace cleanup.
        language: Language of the SDK response.

    Returns:
        Whether to hide any account counters for this activity.
    """
    locked = catalog(language.value).get("Locked", "Locked")
    return status.endswith("Unopened") or label.casefold() in (
        "locked",
        locked.casefold(),
    )


@dataclass(frozen=True)
class Rewards:
    """Featured reward, remaining items and an optional non-item illustration."""

    featured: Item | None
    others: tuple[Item, ...]
    emblem: str = ""

    @property
    def items(self) -> tuple[Item, ...]:
        """Return the featured item followed by the remaining rewards."""
        return (self.featured, *self.others) if self.featured else self.others


def rewards_for(event: Event | EndgameSchedule) -> Rewards:
    """Merge an optional featured item into the reported rewards once.

    Args:
        event: Activity or rotation. Its extra fields can contain a raw
            special_reward object with the provider's original aliases.

    Returns:
        Display rewards in provider order, with a separate emblem for ID zero.
    """
    extra = event.model_extra or {}
    raw = extra.get("special_reward")
    special = (
        Item.model_validate(raw)
        if isinstance(raw, dict) and ("item_id" in raw or "id" in raw)
        else None
    )
    items = list(event.rewards)
    emblem = ""
    if special and not special.id:
        # Some events have a standalone illustration, not an obtainable item.
        emblem = special.icon
        special = None
    if special:
        for index, item in enumerate(items):
            if item.id == special.id:
                items.pop(index)
                special = item.model_copy(
                    update={
                        "name": item.name or special.name,
                        "icon": item.icon or special.icon,
                        "rarity": item.rarity
                        if item.rarity is not None
                        else special.rarity,
                        "quantity": item.quantity
                        if item.quantity is not None
                        else special.quantity,
                    }
                )
                break
    elif items:
        special = items.pop(0)
    return Rewards(special, tuple(items), emblem)
