"""Card results retain the exact SDK response only when requested."""

from __future__ import annotations

from typing import Generic, TypeVar

from hsr_opt import BenchmarkResponse
from pydantic import BaseModel, ConfigDict, Field

from .options import PillowImage

T = TypeVar("T")


class ProfileCharacter(BaseModel):
    """Identify a build in a public showcase or an owner roster.

    Attributes:
        id: Exact character or form ID for character_card.
        name: Localized name, or None if best-effort metadata is missing.
    """

    id: int
    name: str | None


class World(BaseModel):
    """Identify one selectable world from an exploration overview.

    Attributes:
        id: SDK world ID accepted by exploration_card.
        name: Localized world name.
    """

    id: int
    name: str


class RosterNavigation(BaseModel):
    """Describe the visible window into an owner roster.

    Attributes:
        start: One-based position of the first visible character.
        end: Inclusive last position, or zero on an empty roster.
        total: Number of available builds.
        character_ids: Visible character IDs in drawing order.
        previous_start: Prior page start or None.
        next_start: Following page start or None.
    """

    start: int
    end: int
    total: int
    character_ids: list[int]
    previous_start: int | None
    next_start: int | None


class RunNavigation(BaseModel):
    """Describe the selected Currency Wars archive.

    Attributes:
        run_index: Zero-based position in SDK order, zero for an empty archive.
        count: Number of runs available.
        previous_index: Previous valid position, or None.
        next_index: Next valid position, or None.
    """

    run_index: int
    count: int
    previous_index: int | None
    next_index: int | None


class WorldNavigation(BaseModel):
    """Describe the current exploration selection.

    Attributes:
        world_id: The rendered world, or None on the overview.
        world_ids: Available IDs in provider order.
    """

    world_id: int | None
    world_ids: list[int]


class CardResult(BaseModel, Generic[T]):
    """Return one rendered image and optional private SDK data.

    Attributes:
        card: Independent RGB Pillow image, excluded from serialization.
        data: Unmodified SDK response when need_data=True, otherwise None.
            This field is serialized and can include private account data even
            when the corresponding details are hidden in the image.
        navigation: Page, archive or world selection when applicable.
        benchmark: Original optimizer result for a scored build with need_data=True.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True, hide_input_in_errors=True)

    card: PillowImage = Field(exclude=True, repr=False)
    data: T | None = Field(default=None, repr=False)
    navigation: RosterNavigation | RunNavigation | WorldNavigation | None = None
    benchmark: BenchmarkResponse | None = Field(default=None, repr=False)


class ProfileCardResult(CardResult[T]):
    """Give callers the profile image and complete build selection.

    Attributes:
        card: Caller-owned RGB profile card.
        data: Original profile or private roster when requested, otherwise None.
        navigation: Page details on HoYoLAB, otherwise None.
        benchmark: Always None for a profile.
        profile_characters: All names and IDs in SDK order, including private
            roster entries outside the visible page, independent of need_data.
    """

    navigation: RosterNavigation | None = None
    profile_characters: list[ProfileCharacter]


class CurrencyWarsCardResult(CardResult[T]):
    """Return one Currency Wars run and its position in the archive.

    Attributes:
        card: Caller-owned RGB card, including an empty state for no runs.
        data: Full SDK archive only when need_data=True, otherwise None.
        navigation: Zero-based run position, count and adjacent indices.
        benchmark: Always None for Currency Wars.
    """

    navigation: RunNavigation


class ExplorationCardResult(CardResult[T]):
    """Return an exploration card and available world destinations.

    Attributes:
        card: Caller-owned RGB overview or world detail.
        data: Full private exploration response when requested, otherwise None.
        navigation: Selected and available world IDs.
        benchmark: Always None for exploration.
        worlds: World names and IDs on the overview, empty on detail cards.
    """

    navigation: WorldNavigation
    worlds: list[World]
