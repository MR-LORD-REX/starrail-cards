"""Offline coverage of owner progress layouts with synthetic SDK models."""

from datetime import timedelta
from io import BytesIO

import pytest
from hoyo.games.hsr.models.notes import Notes
from hoyo.games.hsr.models.progress import AchievementProgress, ExplorationProgress
from PIL import Image

from starrail_cards.cards.personal.template1 import achievements, exploration, notes
from starrail_cards.cards.personal.utils import artwork_groups, world_for

_META = {"provider": "hoyolab", "language": "en"}
_CDN = "https://act-webstatic.hoyoverse.com/darkmatter/hkrpg/test/"
_FIRST = _CDN + "first.png"
_FIRST_BG = _CDN + "first-bg.png"
_SECOND = _CDN + "second.png"


def _notes():
    return Notes.model_validate(
        {
            "meta": _META,
            "stamina": 180,
            "max_stamina": 300,
            "stamina_recovery": "PT0S",
            "observed_at": "2026-05-01T12:00:00Z",
            "stamina_full_at": "2026-05-01T13:05:09Z",
            "reserved_stamina": 50,
            "reserve_full": False,
            "active_expeditions": 0,
            "max_expeditions": 4,
            "training_score": 100,
            "max_training_score": 500,
            "universe_score": 200,
            "max_universe_score": 12000,
            "echo_of_war_remaining": 2,
            "echo_of_war_limit": 3,
            "period_score": 0,
            "period_max_score": 18000,
        }
    )


def _achievements():
    return AchievementProgress.model_validate(
        {
            "meta": _META,
            "gold": 1,
            "silver": 2,
            "bronze": 4,
            "categories": [
                {
                    "id": 20,
                    "name": "The Arrival",
                    "current": 3,
                    "total": 3,
                    "icon": _FIRST,
                },
                {"id": 12, "name": "The Journey", "current": 1, "total": 5, "icon": ""},
            ],
        }
    )


def _exploration():
    return ExplorationProgress.model_validate(
        {
            "meta": _META,
            "worlds": [
                {
                    "id": 601,
                    "name": "First world",
                    "current": 2,
                    "total": 8,
                    "icon": _FIRST,
                    "bg_icon": _FIRST_BG,
                    "strategy": _CDN + "unused.png",
                    "maps": [
                        {"id": 10, "name": "First area", "current": 2, "total": 2},
                        {"id": 20, "name": "Second area", "current": 0, "total": 3},
                    ],
                },
                {
                    "id": 501,
                    "name": "Second world",
                    "current": 3,
                    "total": 4,
                    "icon": _SECOND,
                    "bg_icon": "",
                },
            ],
        }
    )


def _png():
    out = BytesIO()
    Image.new("RGBA", (72, 40), "white").save(out, "PNG")
    return out.getvalue()


def test_recovery_uses_observation_and_reserve_uses_its_own_status():
    data = _notes()
    assert artwork_groups(data) == []
    assert notes._power_status(data, reserved=False)[0] == "Full in 1h 05m 09s"
    data.stamina_recovery = timedelta(milliseconds=250)
    assert notes._power_status(data, reserved=False)[0] == "Full in 1s"
    data.stamina = data.max_stamina
    assert notes._power_status(data, reserved=False)[0] == "Full"
    initial = notes.render(data, {})
    data.reserve_full = True
    full = notes.render(data, {})
    assert initial.mode == "RGB" and initial.size == (896, 518)
    left = (0, 0, initial.width // 2, initial.height)
    assert initial.crop(left) == full.crop(left)
    assert initial != full


def test_notes_keep_remaining_echoes_and_one_weekly_total():
    data = _notes()
    assert notes._counters(data) == [
        ("Daily Training", 100, 500),
        ("Echo of War", 2, 3),
        ("Accumulated Points", 0, 18000),
    ]
    data.period_max_score = 0
    assert notes._counters(data)[-1] == ("Simulated Universe", 200, 12000)


def test_achievement_series_and_medal_totals_are_independent():
    data = _achievements()
    assert artwork_groups(data) == [(_FIRST,)]
    initial = achievements.render(data, {})
    assert initial.mode == "RGB" and initial.size == (896, 458)
    assert initial != achievements.render(data, {_FIRST: _png()})
    data.gold += 1
    more_medals = achievements.render(data, {})
    assert initial != more_medals
    series = (0, 260, 896, initial.height)
    assert initial.crop(series) == more_medals.crop(series)
    data.categories[0].current = 2
    assert more_medals != achievements.render(data, {})
    data.categories.clear()
    assert achievements.render(data, {}).size == (896, 382)


def test_world_specific_artwork_and_selection_validation():
    data = _exploration()
    assert artwork_groups(data) == [(_FIRST_BG, _FIRST), (_SECOND,)]
    assert artwork_groups(data, world_id=601) == [(_FIRST, _FIRST_BG)]
    assert artwork_groups(data, world_id=501) == [(_SECOND,)]
    assert world_for(data, 501) is data.worlds[1]
    for invalid in (1, 601.0, "601", True):
        with pytest.raises(ValueError, match="world_id"):
            artwork_groups(data, world_id=invalid)
    with pytest.raises(ValueError, match="world_id"):
        artwork_groups(_notes(), world_id=601)


def test_detail_uses_only_selected_world_and_overview_uses_world_aggregates():
    data = _exploration()
    overview = exploration.render(data, {})
    assert overview.mode == "RGB" and overview.size == (896, 448)
    first = exploration.render(data, {}, world_id=601)
    second = exploration.render(data, {}, world_id=501)
    assert first != second
    assert first != exploration.render(data, {_FIRST: _png()}, world_id=601)
    data.worlds[0].maps[1].current += 1
    assert first != exploration.render(data, {}, world_id=601)
    assert overview == exploration.render(data, {})
    assert second == exploration.render(data, {}, world_id=501)
    data.worlds[0].current += 1
    assert overview != exploration.render(data, {})
    data.worlds.clear()
    assert exploration.render(data, {}).size == (896, 266)
