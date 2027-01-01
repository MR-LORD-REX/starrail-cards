"""Project SDK builds into the values and sprite alternatives used for drawing."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlsplit

from hoyo.games.hsr.models.characters import EnkaCharacter, OwnedCharacter
from hsr_opt import BenchmarkResponse

from ...assets_manager import ASSETS, ArtSource, Artwork
from ...errors import CardOptionError
from ...models.options import CharacterOptions

Record = dict[str, Any]
Build = EnkaCharacter | OwnedCharacter


def check_score(data: Build, score: BenchmarkResponse) -> None:
    """Verify the origin and effective character of an optimizer response.

    Args:
        data: Selected build, including its provider.
        score: Prepared optimizer response, possibly for an alternate kit.

    Raises:
        CardOptionError: The provider or character differs from the build.
    """
    check_score_identity(data.meta.provider, data.character.id, score)


def check_score_identity(provider: str, character_id: int, score: BenchmarkResponse) -> None:
    """Check a score before requesting a build or drawing a saved response.

    Args:
        provider: Expected account provider.
        character_id: Exact game character or form ID.
        score: Optimizer response, which may describe a bN kit variant.

    Raises:
        CardOptionError: The provider or either reported character differs.
    """
    ids = (score.characterId, score.mainCharacterUsed.characterId)
    if score.sourceProvider != provider or any(
        kit.split("b", 1)[0] != str(character_id) for kit in ids
    ):
        raise CardOptionError("The benchmark belongs to a different character or provider.")


def _build_data(data: Build) -> Record:
    char = data.character.model_dump(mode="json")
    char["provider"] = data.meta.provider
    return char


def image_url(item: Record) -> str:
    """Prefer Enka icons on both providers to share the same sprite cache."""
    sources = item.get("icon_sources") or {}
    return (
        sources.get("enka")
        or item.get("icon")
        or sources.get("hoyolab")
        or item.get("item_url")
        or ""
    )


def _local_stat(url: str) -> ArtSource | None:
    stem = PurePosixPath(urlsplit(url).path).stem
    if stem.isascii() and stem.isalnum():
        icon = ASSETS / "stats" / (stem + ".webp")
        if icon.is_file():
            return icon
    return None


def stat_icon(stat: Record, artwork: Artwork) -> ArtSource | None:
    """Prefer native packaged stat icons to remote sprites.

    Args:
        stat: Normalized SDK stat or minor trace.
        artwork: Prepared images indexed by exact URL.

    Returns:
        The matching packaged resource or prepared image bytes, if present.
    """
    url = image_url(stat)
    return _local_stat(url) or artwork.get(url)


def eidolons(char: Record) -> list[Record]:
    """Use one source for the extra slot, even when HoYoLAB supplies both representations."""
    extra = char.get("affinitive_eidolons") or char.get("extra_eidolons") or []
    return [*(char.get("eidolons") or [])[:6], *extra[:1]]


def traces(char: Record) -> list[Record]:
    """Enka includes memosprite skills in traces. HoYoLAB exports them separately."""
    nodes = list(char.get("traces") or [])
    anchors = {node.get("anchor") for node in nodes}
    for skill in (char.get("servant_detail") or {}).get("skills", []):
        if (
            skill.get("anchor")
            and skill["anchor"] not in anchors
            and skill.get("item_url")
        ):
            nodes.append(
                {**skill, "type": skill["point_type"], "icon": skill["item_url"]}
            )
            anchors.add(skill["anchor"])
    return nodes


def artwork_groups(
    data: Build, *, options: CharacterOptions, score: BenchmarkResponse | None = None
) -> list[tuple[str, ...]]:
    """List the images used by this build, including optional optimizer artwork.

    Args:
        data: One typed build and player envelope.
        options: Character rendering settings.
        score: Effective optimizer result, if scoring is enabled.

    Returns:
        URL groups for the selected equipment, character art and layout.
    """
    char = _build_data(data)
    urls: list[str | None] = [] if options.artwork is not None else [data.character.icon.gacha]
    stats = list((char.get("stats") or {}).values())
    cone = char.get("light_cone")
    if score is not None:
        used = score.mainCharacterUsed
        if not cone or used.lightConeId != str(cone["id"]):
            cone = None
            if used.lightConeId:
                urls.append(used.lightConeIcon)
        for member in score.teamUsed:
            urls.extend((member.icon, member.lightConeIcon))
            urls.extend(effect.icon for effect in member.setEffects)
            for effect in (member.selectedRelicsSet, member.selectedPlanarSet):
                if effect:
                    urls.append(effect.icon)
        urls.extend(
            stat.icon for stat in score.combatStats.values()
            if stat.type != "ElationDamageAddedRatio" and stat.icon and not _local_stat(stat.icon)
        )
    if cone:
        urls.append((cone.get("icon") or {}).get("image"))
        if cone.get("stats_available", True):
            stats.extend(cone.get("stats") or [])
    relics = char.get("relics") or []
    for relic in relics:
        stats.extend(relic.get("stats") or [])
    nodes = [] if options.benchmark else traces(char)
    for item in [*relics, *eidolons(char), *nodes]:
        if item.get("anchor") and item["type"] == 1:
            stats.append(item)
        else:
            urls.append(image_url(item))
    urls.extend(url for stat in stats if (url := image_url(stat)) and not _local_stat(url))
    return [(url,) for url in dict.fromkeys(urls) if url]
