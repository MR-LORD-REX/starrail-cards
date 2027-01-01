"""Synthetic SDK responses exercise both roster layouts and the overview."""

from io import BytesIO

import pytest
from hoyo.games.hsr.models.characters import OwnedCharacters
from hoyo.games.hsr.models.profile import EnkaProfile, Info
from PIL import Image

from starrail_cards.cards.profile.template1 import enka_profile, hoyo_profile, info
from starrail_cards.cards.profile.utils import artwork_groups, page_for
from starrail_cards.cards.typography import ProfileCanvas
from starrail_cards.i18n import catalog

_CDN = "https://act-webstatic.hoyoverse.com/darkmatter/hkrpg/test/"
_AVATAR = _CDN + "avatar.png"
_DIVISION = _CDN + "division.png"


def _roster(n=10):
    return OwnedCharacters.model_validate(
        {
            "meta": {"provider": "hoyolab", "language": "en"},
            "uid": "800000001",
            "player": {"uid": "800000001", "nickname": "Sky", "profile_icon": _AVATAR},
            "characters": [
                {
                    "id": i,
                    "name": f"Hero {i}",
                    "level": 80,
                    "traces": [],
                    "icon": {"character_id": i},
                    "figure_path": f"{_CDN}{i}.png",
                }
                for i in range(1200, 1200 + n)
            ],
        }
    )


def _showcase():
    return EnkaProfile.model_validate(
        {
            "meta": {"provider": "enka", "language": "en"},
            "uid": "800000001",
            "region": "ASIA",
            "player": {
                "uid": 800000001,
                "nickname": "Blaze",
                "level": 70,
                "stats": {"character_count": 7, "music_count": 0},
                "signature": "The stars are waiting.",
                "birthday": 229,
            },
            "characters": [
                {
                    "id": 1200,
                    "name": None,
                    "icon": None,
                    "level": 75,
                    "element": None,
                    "path": None,
                    "rarity": None,
                    "light_cone": {
                        "name": "A Very Long Light Cone Name",
                        "icon": None,
                        "level": 50,
                        "path": "Mage",
                        "rarity": 4,
                    },
                }
            ],
        }
    )


def _overview():
    return Info.model_validate(
        {
            "meta": {"provider": "hoyolab", "language": "ja"},
            "uid": "800000001",
            "region": "prod_official_asia",
            "player": {"uid": "800000001", "nickname": "Achievements"},
            "overview": {
                "active_days": 50,
                "characters": 27,
                "achievements": 62,
                "chests": 0,
                "season_title": "Previous period",
            },
            "moc": {
                "status": "available",
                "data": {
                    "schedule": "2",
                    "schedule_id": None,
                    "best_floor": "Level 12",
                    "best_floor_id": 12,
                    "stars": 36,
                    "extra_stars": 1,
                    "battles": 0,
                },
            },
            "pure_fiction": {"status": "failed"},
            "shadow": {"status": "not_played"},
            "anomaly": {"status": "unavailable"},
            "currency_wars": {
                "status": "available",
                "data": {
                    "division": {"name": "Gold", "icon": _DIVISION},
                    "season_level": 2,
                    "weekly_score": 0,
                    "max_weekly_score": 18000,
                    "unlocked": True,
                    "has_played": True,
                },
            },
        }
    )


def _png():
    out = BytesIO()
    Image.new("RGBA", (50, 96), "tomato").save(out, "PNG")
    return out.getvalue()


def test_one_based_window_limits_downloads_and_draws_only_visible_characters():
    roster = _roster()
    first, last = page_for(roster, 1), page_for(roster, 9)
    assert (first.previous_start, first.end, first.next_start) == (None, 8, 9)
    assert (last.previous_start, last.end, last.next_start) == (1, 10, None)
    assert last.characters == roster.characters[8:]
    groups = artwork_groups(roster, start=9)
    assert groups[0] == (_AVATAR,)
    assert [url[0] for url in groups[1:]] == [f"{_CDN}1208.png", f"{_CDN}1209.png"]
    assert groups[1][1:] == (
        last.characters[0].icon.gacha,
        last.characters[0].icon.round,
    )
    image = hoyo_profile.render(roster, {groups[1][0]: _png()}, start=9)
    assert image.mode == "RGB" and image.size == (828, 399)
    roster.characters[0].name = "Excluded from this page"
    assert image == hoyo_profile.render(roster, {groups[1][0]: _png()}, start=9)


def test_empty_roster_and_invalid_positions():
    roster = _roster(0)
    page = page_for(roster)
    assert (page.start, page.end, page.total) == (1, 0, 0)
    assert page.next_start is None and page.previous_start is None
    assert hoyo_profile.render(roster, {}).size == (828, 340)
    for invalid in (0, -1, 2, True, 1.0):
        with pytest.raises(ValueError):
            artwork_groups(roster, start=invalid)


def test_showcase_handles_partial_metadata_without_mutating_the_sdk_model():
    profile = _showcase()
    original = profile.model_copy(deep=True)
    (group,) = artwork_groups(profile)
    assert len(group) == 1 and group[0].endswith("AvatarDrawCard/1200.png")
    no_art = enka_profile.render(profile, {})
    assert no_art.mode == "RGB" and no_art.width == 828
    assert no_art == enka_profile.render(profile, {group[0]: b"bad data"})
    assert no_art != enka_profile.render(profile, {group[0]: _png()})
    assert profile == original


def test_mismatched_profile_is_rejected_before_selecting_artwork():
    profile = _showcase()
    profile.player.uid += 1
    with pytest.raises(ValueError, match="UID"):
        artwork_groups(profile)
    roster = _roster()
    roster.meta.provider = "enka"
    with pytest.raises(ValueError, match="provider"):
        artwork_groups(roster)


def test_info_preserves_provider_text_and_separates_stars_and_section_status(
    monkeypatch,
):
    data = _overview()
    assert artwork_groups(data) == [(_DIVISION,)]
    labels = []
    original = ProfileCanvas.label

    def record(canvas, x, y, text, *args, **kwargs):
        labels.append(text)
        return original(canvas, x, y, text, *args, **kwargs)

    monkeypatch.setattr(ProfileCanvas, "label", record)
    image = info.render(data, {_DIVISION: _png()})
    assert image.mode == "RGB" and image.size == (828, 952)
    ja = catalog("ja")
    for label in ("Achievements", "Previous period"):
        assert label in labels and ja[label] in labels
    for label in ("Extra", "Not played", "Could not load", "Unavailable"):
        assert ja[label] in labels
    assert "36" in labels and "1" in labels and "37" not in labels
    data.currency_wars.data.unlocked = False
    assert artwork_groups(data) == []
    labels.clear()
    info.render(data, {})
    assert ja["Locked"] in labels and ja["Weekly score"] not in labels
