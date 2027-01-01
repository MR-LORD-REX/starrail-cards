"""Small, synthetic SDK models for offline character and client tests."""

from typing import Literal

from hoyo.games.hsr.models.characters import EnkaCharacter, OwnedCharacter
from hsr_opt import BenchmarkResponse

_UID = "800000001"
_CDN = "https://enka.network/ui/hsr/SpriteOutput/"


def _build(provider: Literal["enka", "hoyolab"]) -> dict:
    return {
        "meta": {"provider": provider, "language": "en"},
        "uid": _UID,
        "player": {"uid": _UID, "nickname": "Stargazer"},
        "character": {
            "provider": provider,
            "id": 1003,
            "name": "Nova",
            "level": 80,
            "ascension": 6,
            "rarity": 5,
            "path": "Mage",
            "element": "Fire",
            "icon": {"character_id": 1003},
            "traces": [
                {
                    "id": 100301,
                    "type": 2,
                    "anchor": "Point01",
                    "level": 6,
                    "max_level": 6,
                    "icon": _CDN + "SkillIcons/test.png",
                }
            ],
            "stats": {
                "MaxHP": {
                    "type": "MaxHP",
                    "base_value": 2000,
                    "added_value": 1200,
                    "value": 3200,
                    "icon": _CDN + "IconMaxHP.png",
                },
                "CriticalDamage": {"type": "CriticalDamage", "value": 1.62},
            },
            "light_cone": {
                "id": 23000,
                "level": 80,
                "ascension": 6,
                "superimpose": 1,
                "name": "Night Sky",
                "icon": {"light_cone_id": 23000},
                "rarity": 5,
                "stats": [{"type": "Attack", "value": 500}],
            },
            "relics": [
                {
                    "id": 610101,
                    "level": 15,
                    "type": 1,
                    "rarity": 5,
                    "set_id": 101,
                    "stats": [
                        {"type": "HPDelta", "value": 705},
                        {"type": "CriticalDamage", "value": 0.168, "roll_count": 3},
                    ],
                    "icon": _CDN + "RelicIcon/610101.png",
                }
            ],
        },
    }


def enka_build() -> EnkaCharacter:
    """Return a fresh public build with the Enka player envelope."""
    data = _build("enka")
    data["player"].update(
        uid=int(_UID), level=70, stats={"character_count": 4, "music_count": 0}
    )
    return EnkaCharacter.model_validate(data)


def owner_build() -> OwnedCharacter:
    """Return a fresh owner build with native preferred substats."""
    data = _build("hoyolab")
    data["character"]["preferred_stats"] = {
        "recommended": ["CriticalDamage"],
        "custom": [],
        "is_custom_valid": False,
        "selected": ["CriticalDamage"],
        "source": "recommended",
        "counts": {"CriticalDamage": 3},
        "total": 3,
    }
    return OwnedCharacter.model_validate(data)


def benchmark_for(data: EnkaCharacter | OwnedCharacter) -> BenchmarkResponse:
    """Build a validated saved score for the synthetic equipment and provider."""
    char = data.character
    cone = char.light_cone
    main = {
        "eidolon": char.eidolons_unlocked,
        "lightConeId": str(cone.id) if cone else None,
        "superimposition": cone.superimpose if cone else None,
    }
    return BenchmarkResponse.model_validate(
        {
            "requestId": "offline",
            "engineRevision": "test",
            "dataVersion": "test",
            "assumptionsVersion": "test",
            "inputHash": "test",
            "configurationHash": "test",
            "sourceProvider": data.meta.provider,
            "characterId": str(char.id),
            "mainCharacterUsed": {
                **main,
                "characterId": str(char.id),
                "icon": char.icon.round,
                "lightConeIcon": cone.icon.image if cone else None,
            },
            "mainCharacterChanges": {
                "applied": False,
                "original": main,
                "effective": main,
                "changedFields": [],
                "affinitiveEidolonIds": [],
                "supportedAffinitiveEidolonIds": [],
            },
            "teamMode": "default",
            "normalizationPolicy": "fribbels_max",
            "assumptions": [],
            "warnings": [],
            "benchmark": {
                "mode": "dps",
                "metric": "comboDamage",
                "unit": "damage",
                "actualValue": 88200,
                "baselineValue": 0,
                "benchmarkValue": 100000,
                "perfectionValue": 150000,
                "scorePercent": 88.2,
                "grade": "A+",
                "eligibility": "eligible",
                "breakpointStatus": {"hardPassed": True, "failures": []},
                "effectiveSpeedTarget": None,
            },
            "teamUsed": [
                {
                    "characterId": member,
                    "icon": _CDN + f"AvatarRoundIcon/{member}.png",
                    "eidolon": 0,
                    "lightConeId": None,
                    "lightConeIcon": None,
                    "superimposition": None,
                    "setEffects": [],
                    "selectedRelicsSet": None,
                    "selectedPlanarSet": None,
                }
                for member in ("1001", "1002", "1004")
            ],
            "primaryActionId": None,
            "primaryEntityId": None,
            "combatStats": {
                "MaxHP": {
                    "type": "MaxHP",
                    "name": "HP",
                    "value": 3300,
                    "base_value": 3200,
                    "added_value": 100,
                    "icon": _CDN + "IconMaxHP.png",
                    "formatted_value": "3300",
                    "is_percentage": False,
                }
            },
            "deltaStats": {},
            "relicScores": [
                {
                    "type": 1,
                    "slot": "head",
                    "itemId": "610101",
                    "setId": "101",
                    "icon": None,
                    "scorePercent": 75.5,
                    "grade": "B+",
                    "mainStatCorrect": True,
                }
            ],
            "comboDamage": 88200,
            "damageDistribution": [
                {
                    "actionIndex": 0,
                    "actionId": "ultimate",
                    "actionType": "ULT",
                    "outputCategory": "damage",
                    "value": 88200,
                    "sharePercent": 100,
                }
            ],
        }
    )
