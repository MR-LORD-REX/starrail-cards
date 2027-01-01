"""Arrange HoYoLAB warp pools in chronological UTC windows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from hoyo.games.hsr.models.calendar import Banners, FeaturedItem

from ..calendar import utc, validate_window

PATHS = {
    "1": ("warrior", "Destruction"),
    "2": ("rogue", "The Hunt"),
    "3": ("mage", "Erudition"),
    "4": ("shaman", "Harmony"),
    "5": ("warlock", "Nihility"),
    "6": ("knight", "Preservation"),
    "7": ("priest", "Abundance"),
    "8": ("memory", "Remembrance"),
    "9": ("elation", "Elation"),
}


@dataclass(frozen=True)
class Featured:
    """One warp entry with native artwork alternatives and optional classifiers."""

    id: int
    name: str
    rarity: int
    kind: str
    urls: tuple[str, ...]
    element: str
    path: str

    @property
    def key(self) -> tuple[str, int]:
        """Disambiguate a character and a Light Cone with the same ID."""
        return self.kind, self.id


@dataclass(frozen=True)
class Window:
    """All character and Light Cone pools for one UTC interval and version."""

    starts_at: datetime
    ends_at: datetime
    version: str
    characters: tuple[Featured, ...]
    light_cones: tuple[Featured, ...]


@dataclass(frozen=True)
class Schedule:
    """Chronological warp windows and the server's observation time."""

    windows: tuple[Window, ...]
    server_time: datetime


def _featured(data: FeaturedItem, kind: str) -> Featured:
    extra = data.model_extra or {}
    sources = (extra.get("item_avatar_icon_path"), data.icon)
    return Featured(
        id=data.id,
        name=data.name,
        rarity=data.rarity,
        kind=kind,
        urls=tuple(
            dict.fromkeys(u for u in sources if isinstance(u, str) and u.strip())
        ),
        element=str(extra.get("damage_type_name") or "").lower(),
        path=str(extra.get("avatar_base_type") or ""),
    )


def normalize(data: Banners) -> Schedule:
    """Group matching UTC intervals and game versions.

    Args:
        data: Typed HoYoLAB warp schedule.

    Returns:
        Chronological windows preserving first-seen order within each kind.

    Raises:
        ValueError: No windows were supplied, a timestamp is naive or an
            interval ends before or at its start.
    """
    pools: dict[
        tuple[datetime, datetime, str],
        tuple[dict[int, Featured], dict[int, Featured]],
    ] = {}
    for column, (kind, entries) in enumerate(
        (("character", data.characters), ("light-cone", data.light_cones))
    ):
        for pool in entries:
            validate_window(pool.time)
            key = (utc(pool.time.starts_at), utc(pool.time.ends_at), pool.version)
            items = pools.setdefault(key, ({}, {}))[column]
            for item in pool.characters if column == 0 else pool.light_cones:
                items.setdefault(item.id, _featured(item, kind))
    windows = tuple(
        Window(start, end, version, tuple(chars.values()), tuple(cones.values()))
        for (start, end, version), (chars, cones) in sorted(pools.items())
    )
    if not windows:
        raise ValueError("No banner schedules were supplied.")
    return Schedule(windows, utc(data.server_time))


def artwork_groups(data: Banners) -> list[tuple[str, ...]]:
    """Collect native artwork candidates for the featured entries.

    Args:
        data: Typed HoYoLAB warp schedule.

    Returns:
        Distinct URL groups, preferring each item's portrait over its icon.

    Raises:
        ValueError: The schedule is empty or has invalid timestamps.
    """
    return list(
        dict.fromkeys(
            item.urls
            for window in normalize(data).windows
            for item in (*window.characters, *window.light_cones)
            if item.urls
        )
    )
