"""Select personal progress and its public icon URLs without fetching anything."""

from __future__ import annotations

from hoyo.games.hsr.models.notes import Notes
from hoyo.games.hsr.models.progress import (
    AchievementCategory,
    AchievementProgress,
    ExplorationProgress,
    WorldProgress,
)


def world_for(data: ExplorationProgress, world_id: int) -> WorldProgress:
    """Select one world by its SDK ID.

    Args:
        data: Full exploration response.
        world_id: Exact world identifier from the response.

    Returns:
        The corresponding world and its original map entries.

    Raises:
        ValueError: The selected ID is absent or is not an integer.
    """
    if type(world_id) is not int:
        raise ValueError("world_id must be an integer.")
    for world in data.worlds:
        if world.id == world_id:
            return world
    raise ValueError("The selected world_id is absent from this exploration response.")


def _icon_url(group: AchievementCategory | WorldProgress, key: str = "icon") -> str:
    """Read a public icon URL retained by the SDK as an extra field."""
    value = (group.model_extra or {}).get(key)
    return value if isinstance(value, str) and value.strip() else ""


def _world_icons(world: WorldProgress, *, detail: bool) -> tuple[str, ...]:
    """Keep the same fallback order when planning and drawing each emblem."""
    keys = ("icon", "bg_icon") if detail else ("bg_icon", "icon")
    return tuple(dict.fromkeys(url for key in keys if (url := _icon_url(world, key))))


def artwork_groups(
    data: Notes | AchievementProgress | ExplorationProgress,
    *,
    world_id: int | None = None,
) -> list[tuple[str, ...]]:
    """List the icon alternatives used by the selected layout.

    Args:
        data: One owner progress response.
        world_id: Optional exploration world ID. Omit it to show all worlds.

    Returns:
        Distinct groups of public URLs in drawing order. Each group lists the
        preferred image first, followed by any fallbacks. Notes use package art.

    Raises:
        ValueError: A world was selected for a different card or is missing.
    """
    if isinstance(data, ExplorationProgress):
        worlds = data.worlds if world_id is None else [world_for(data, world_id)]
        groups = (_world_icons(world, detail=world_id is not None) for world in worlds)
        return list(dict.fromkeys(group for group in groups if group))
    if world_id is not None:
        raise ValueError("Only exploration cards accept world_id.")
    if isinstance(data, AchievementProgress):
        return list(
            dict.fromkeys((url,) for cat in data.categories if (url := _icon_url(cat)))
        )
    return []
