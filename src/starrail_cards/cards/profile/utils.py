"""Roster windows and image selection for the two profile providers."""

from __future__ import annotations

from dataclasses import dataclass

from hoyo.core.models import PlayerInfo
from hoyo.games.hsr.models.character import Character, CharacterIcon, CharacterSummary
from hoyo.games.hsr.models.characters import OwnedCharacters
from hoyo.games.hsr.models.profile import EnkaProfile, Info

from ...assets_manager import Artwork

PAGE_SIZE = 8
RosterEntry = CharacterSummary | Character


def _validate_identity(data: OwnedCharacters | EnkaProfile | Info) -> None:
    provider = "enka" if isinstance(data, EnkaProfile) else "hoyolab"
    if data.meta.provider != provider:
        raise ValueError("The profile provider does not match its response type.")
    if str(data.player.uid) != data.uid:
        raise ValueError("The profile and player UIDs differ.")


@dataclass(frozen=True)
class HoYoLABPage:
    """A one-based window into an owner's roster.

    Attributes:
        roster: Full SDK response retained for pagination.
        start: First position to display, counting from one.
        player: Identity and personal artwork supplied with the roster.
        uid: Game UID of the roster owner.
        total: Number of builds in the full roster.
        end: Last visible one-based position, or zero for an empty roster.
        characters: Up to eight visible builds in provider order.
        previous_start: Previous window start, or None on the first page.
        next_start: Next window start, or None on the final page.
    """

    roster: OwnedCharacters
    start: int = 1

    def __post_init__(self) -> None:
        _validate_identity(self.roster)
        if type(self.start) is not int or not 1 <= self.start <= max(1, self.total):
            raise ValueError(
                f"Choose a starting character from 1 to {max(1, self.total)}."
            )

    @property
    def player(self) -> PlayerInfo:
        """Return the profile identity from the full roster."""
        return self.roster.player

    @property
    def uid(self) -> str:
        """Return the roster owner's game UID."""
        return self.roster.uid

    @property
    def total(self) -> int:
        """Return the number of builds available across all pages."""
        return len(self.roster.characters)

    @property
    def end(self) -> int:
        """Return the inclusive end position, or zero when empty."""
        return min(self.start + PAGE_SIZE - 1, self.total)

    @property
    def characters(self) -> list[Character]:
        """Return only the builds visible on this card."""
        return self.roster.characters[self.start - 1 : self.end]

    @property
    def previous_start(self) -> int | None:
        """Return the previous starting position if available."""
        return max(1, self.start - PAGE_SIZE) if self.start > 1 else None

    @property
    def next_start(self) -> int | None:
        """Return the next starting position if available."""
        return self.end + 1 if self.end < self.total else None


def page_for(data: OwnedCharacters, start: int = 1) -> HoYoLABPage:
    """Select up to eight consecutive character builds.

    Args:
        data: Complete owner roster.
        start: One-based position of the first build on the page.

    Returns:
        The selected window and its navigation positions.

    Raises:
        ValueError: The response identity or start position is invalid.
    """
    return HoYoLABPage(data, start)


Profile = EnkaProfile | HoYoLABPage


@dataclass(frozen=True)
class CharacterArtwork:
    """Prepared images for one tile, including the selected portrait variant."""

    figure: bytes | None
    splash: bytes | None
    portrait: bytes | None
    light_cone: bytes | None


@dataclass(frozen=True)
class ProfileArtwork:
    """Header, tile and optional division images used by the profile layouts."""

    avatar: bytes | None
    background: bytes | None
    division: bytes | None
    characters: dict[int, CharacterArtwork]


def _header_urls(profile: Profile | Info) -> tuple[str | None, str | None, str | None]:
    if not isinstance(profile, HoYoLABPage):
        _validate_identity(profile)
    if isinstance(profile, EnkaProfile):
        return profile.player.icon, None, None
    if isinstance(profile, HoYoLABPage):
        return profile.player.profile_icon, profile.player.background_image, None

    section = profile.currency_wars
    brief = section.data
    division = None
    if section.status == "available" and brief and brief.unlocked and brief.has_played:
        division = brief.division.icon
    return (
        profile.profile_icon or profile.player.profile_icon,
        profile.background_image or profile.player.background_image,
        division,
    )


def _tile_urls(
    char: RosterEntry,
) -> tuple[tuple[str | None, str, str | None], tuple[str | None, ...]]:
    """Prefer a native figure, then the exact form's splash, then a round icon."""
    splash = CharacterIcon(character_id=char.id).gacha
    if isinstance(char, Character):
        portrait = (char.figure_path, splash, char.icon.round)
        cone = char.light_cone
        return portrait, (cone.icon.image, cone.icon_sources.hoyolab) if cone else ()
    return (None, splash, char.icon), (char.light_cone.icon,) if char.light_cone else ()


def artwork_groups(
    data: OwnedCharacters | EnkaProfile | Info, *, start: int = 1
) -> list[tuple[str, ...]]:
    """List public artwork for the selected page, showcase or overview.

    Args:
        data: Typed response for one profile card.
        start: One-based starting position for a HoYoLAB roster.

    Returns:
        Distinct URL groups in layout order. Each group lists its preferred
        source first and any alternative images for the same slot after it.

    Raises:
        ValueError: The provider, UID or roster position is invalid.
    """
    profile: Profile | Info
    if isinstance(data, OwnedCharacters):
        profile = page_for(data, start)
    else:
        if start != 1:
            raise ValueError("Only a HoYoLAB roster accepts a starting position.")
        profile = data
    groups: list[tuple[str, ...]] = [
        (url,) for url in _header_urls(profile) if url and url.strip()
    ]
    if not isinstance(profile, Info):
        for char in profile.characters:
            for sources in _tile_urls(char):
                group = tuple(
                    dict.fromkeys(url for url in sources if url and url.strip())
                )
                if group:
                    groups.append(group)
    return list(dict.fromkeys(groups))


def _resolve_artwork(profile: Profile | Info, artwork: Artwork) -> ProfileArtwork:
    """Map already prepared bytes to their exact roles without loading files."""

    def image(url: str | None) -> bytes | None:
        return artwork.get(url) if url else None

    avatar, background, division = _header_urls(profile)
    characters = {}
    if not isinstance(profile, Info):
        for char in profile.characters:
            (figure, splash, portrait), cones = _tile_urls(char)
            cone = next((data for url in cones if (data := image(url))), None)
            characters[char.id] = CharacterArtwork(
                image(figure), image(splash), image(portrait), cone
            )
    return ProfileArtwork(image(avatar), image(background), image(division), characters)
