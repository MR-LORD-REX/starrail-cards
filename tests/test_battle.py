"""Offline checks for battle selection, artwork and multilingual rendering."""

from decimal import Decimal
from io import BytesIO

import pytest
from hoyo.games.hsr.enums import Mode, Schedule
from hoyo.games.hsr.models.endgame import (
    AnomalyRecords,
    CurrencyWars,
    EndgameRecord,
)
from PIL import Image

from starrail_cards.cards import typography
from starrail_cards.cards.endgame_battle._details import damage_rows, encounters
from starrail_cards.cards.endgame_battle.template1 import AS, CW, MOC, PF, anomaly
from starrail_cards.cards.endgame_battle.template1._scheduled import floor_title, score
from starrail_cards.cards.endgame_battle.utils import (
    archive_at,
    artwork_groups,
    floors,
    period_for,
)
from starrail_cards.errors import CardOptionError
from starrail_cards.i18n import catalog

META = {"provider": "hoyolab", "language": "en"}
UID = "800000001"
CDN = "https://act-webstatic.hoyoverse.com/darkmatter/hkrpg/test"


@pytest.fixture
def sprite():
    stream = BytesIO()
    Image.new("RGBA", (48, 48), (190, 105, 80, 255)).save(stream, "PNG")
    return stream.getvalue()


@pytest.fixture
def labels(monkeypatch):
    """Capture the actual strings drawn after fitting and wrapping."""
    lines = []
    original = typography.draw_runs

    def capture(text, *args, **kwargs):
        lines.append(text)
        return original(text, *args, **kwargs)

    monkeypatch.setattr(typography, "draw_runs", capture)
    return lines


def period(number, status):
    return {
        "id": number,
        "name": f"Period {number}",
        "status": status,
        "begin_time": {"year": 2026, "month": number, "day": 1, "hour": 4},
        "end_time": {"year": 2026, "month": number + 1, "day": 1, "hour": 4},
        "upper_boss": {"icon": f"{CDN}/boss-{number}.png", "name": f"Boss {number}"},
    }


def team(node):
    return {
        "avatars": [
            {"id": node, "rank": 0, "element": "Thunder", "icon": f"{CDN}/{node}.png"}
        ],
        "challenge_time": {"year": 2026, "month": 3, "day": 9, "hour": 22, "minute": 5},
    }


def scheduled(mode, **options):
    fields = {
        "meta": META,
        "mode": mode,
        "schedule": Schedule.CURRENT,
        "periods": [period(3, "Running"), period(2, "End")],
        "stars": 3,
        "battles": 1,
    }
    return EndgameRecord.model_validate({**fields, **options})


def test_moc_keeps_zeroes_and_best_clear_but_skips_auto_clears(sprite, labels):
    record = scheduled(
        Mode.MOC,
        schedule_id=2,
        best_floor_detail={
            "id": 12,
            "name": "Period 2 (XII)Starward Mode",
            "turns": 0,
            "stars": 4,
            "extra_stars": 1,
            "team_1": team(1),
            "team_2": team(2),
        },
        floors=[
            {"id": 11, "name": "Auto", "is_fast": True, "team_1": team(3)},
            {"id": 1, "name": "Other", "is_chaos": False, "team_1": team(4)},
        ],
    )
    assert period_for(record).id == 2
    assert floors(record) == [record.best_floor_detail]
    assert artwork_groups(record) == [(f"{CDN}/1.png",), (f"{CDN}/2.png",)]
    image = MOC.render(record, {f"{CDN}/1.png": sprite}, uid=UID)
    assert image.mode == "RGB" and image.size == (960, 499)
    assert {
        "E0",
        "0 cycles",
        "Period 2",
        "Floor XII   /   Starward Mode",
        f"UID {UID}",
    } <= set(labels)
    assert any("22:05" in line for line in labels)
    record.floors.append(record.best_floor_detail)
    assert len(floors(record)) == 1


def test_pure_fiction_preserves_third_team_and_localized_stage_suffix(labels):
    node = {**team(3), "score": 0, "buff": {"name_mi18n": "Third bonus"}}
    record = scheduled(
        Mode.PURE_FICTION,
        floors=[
            {
                "id": 4,
                "name": "Echo (IV)Starward Mode",
                "team_1": {**team(1), "score": 10},
                "team_2": {**team(2), "score": 20},
                "team_3": node,
            }
        ],
    )
    floor = record.floors[0]
    assert score(floor) == 30
    image = PF.render(record, {}, uid=UID)
    assert image.mode == "RGB" and image.width == 960
    assert {"Node 3", "Third bonus", "Score 30"} <= set(labels)
    floor.team_2.score = None
    assert score(floor) is None
    floor.name = "漆黒の残響・その12星拓きモード"
    assert (
        floor_title(floor, "漆黒の残響", "漆黒の残響・その12")
        == "その12   /   星拓きモード"
    )
    with pytest.raises(CardOptionError):
        MOC.render(record, {}, uid=UID)


def test_shadow_empty_period_uses_only_selected_boss_and_locale(labels):
    record = scheduled(
        Mode.SHADOW,
        schedule=Schedule.PREVIOUS,
        has_data=False,
        meta={**META, "language": "ja"},
    )
    assert artwork_groups(record) == [(f"{CDN}/boss-2.png",)]
    image = AS.render(record, {}, uid=UID)
    assert image.size == (960, 421)
    assert "Boss 2" in labels and "Boss 3" not in labels
    assert catalog("ja")["No battles recorded"] in labels
    record.schedule_id = 99
    assert period_for(record) is None
    assert artwork_groups(record) == []


def test_anomaly_uses_first_period_and_joins_knights_by_maze_id(labels, sprite):
    current = {
        "period": period(3, "Running"),
        "has_data": True,
        "battles": 5,
        "mob_stars": 3,
        "boss_stars": 2,
        "boss_info": {"name": "Keeper", "icon": f"{CDN}/keeper.png"},
        "boss_record": {**team(1), "round_num": 0, "star_num": 2},
        "mob_infos": [
            {"maze_id": 42, "name": "Absent"},
            {"maze_id": 41, "name": "Knight"},
        ],
        "mob_records": [
            {**team(2), "maze_id": "41", "round_num": 1},
            {**team(3), "maze_id": 42, "has_challenge_record": False},
        ],
    }
    older = {**current, "boss_record": team(4), "battles": 99}
    record = AnomalyRecords.model_validate(
        {
            "meta": META,
            "records": [current, older],
            "best": {"battles": 97, "boss_stars": 3, "mob_stars": 8},
        }
    )
    boss, absent, knight = encounters(record.records[0])
    assert boss.boss and boss.battle.round_num == 0
    assert absent.battle is None and knight.battle.round_num == 1
    groups = artwork_groups(record)
    assert groups == [(f"{CDN}/keeper.png",), (f"{CDN}/1.png",), (f"{CDN}/2.png",)]
    image = anomaly.render(record, {url: sprite for (url,) in groups}, uid=UID)
    assert image.mode == "RGB" and image.width == 960
    assert {"5", "0 cycles", "1 cycle", "No record"} <= set(labels)
    assert "97" not in labels and "99" not in labels
    empty = record.model_copy(update={"records": []})
    assert artwork_groups(empty) == []
    assert anomaly.render(empty, {}, uid=UID).size == (960, 297)


def archive(number):
    root = f"{CDN}/{number}"
    pilot = {
        "id": 7,
        "avatar_id": 1101,
        "name": f"Pilot {number}",
        "icon": f"{root}/role.png",
        "stars": 2,
        "rarity": 4,
        "is_trial": True,
        "equipment": [
            {"id": 5, "name": "Lens", "icon": f"{root}/gear.png", "category": "Basic"}
        ],
    }
    return {
        "type": "ArchiveTypeNormal",
        "brief": {
            "remain_hp": 0,
            "total_coin": number * 111,
            "archive_time": "2026-03-09 04:10:05",
            "division": {"icon": f"{root}/division.png", "name": f"Rank {number}"},
        },
        "lineup": {
            "front_roles": [pilot],
            "trait_list": [
                {"trait_id": "7", "trait_name": "Pulse", "icon": f"{root}/trait.png"}
            ],
            "spot_light_list": [
                {"role_id": 7, "role_icon": pilot["icon"], "name": "Armor"}
            ],
            "damage_list": [
                {"id": "7", "damage_type": "DamageTypeRole", "damage": "42"},
                {"id": 7, "damage_type": "DamageTypeTrait", "damage": "45.125"},
                {"id": 8, "damage_type": "DamageTypeRole", "damage": "0"},
                {"id": 9, "damage_type": "DamageTypeRole", "damage": "NaN"},
            ],
        },
    }


@pytest.fixture
def wars():
    return CurrencyWars.model_validate(
        {
            "meta": META,
            "archives": [archive(1), archive(2)],
            "brief": {
                "division": {"name": "Current"},
                "season_level": 2,
                "weekly_score": 11,
                "max_weekly_score": 45,
                "unlocked": True,
                "has_played": True,
            },
        }
    )


def test_currency_wars_run_selection_and_damage_source_identity(wars, labels, sprite):
    assert archive_at(wars, 0) is wars.archives[0]
    selected = archive_at(wars, 1)
    rows = damage_rows(selected.lineup)
    assert [(row.name, row.amount) for row in rows] == [
        ("Pulse", Decimal("45.125")),
        ("Pilot 2", 42),
        ("Unknown #8", 0),
    ]
    assert rows[0].bond and not rows[1].bond
    groups = artwork_groups(wars, run_index=1)
    assert len(groups) == 4 and all(url.startswith(f"{CDN}/2/") for (url,) in groups)
    art = {url: sprite for (url,) in groups}
    image = CW.render(wars, art, uid=UID, run_index=1)
    assert image.mode == "RGB" and image.width == 960
    assert {"Rank 2", "222", "Pulse", "Pilot 2", "0"} <= set(labels)
    assert "Current" not in labels and "Rank 1" not in labels
    assert any("02 / 02" in label for label in labels)
    wars.archives[0].brief.total_coin = 999
    assert image == CW.render(wars, art, uid=UID, run_index=1)
    assert image != CW.render(wars, art, uid=UID)


@pytest.mark.parametrize("index", [-1, 2, False, 1.5, "1"])
def test_currency_wars_rejects_invalid_index_for_artwork_and_render(wars, index):
    with pytest.raises(CardOptionError, match="run_index"):
        artwork_groups(wars, run_index=index)
    with pytest.raises(CardOptionError, match="run_index"):
        CW.render(wars, {}, uid=UID, run_index=index)


def test_currency_wars_empty_and_locked_states(wars, labels):
    wars.archives.clear()
    assert artwork_groups(wars) == []
    assert CW.render(wars, {}, uid=UID).size == (960, 250)
    assert "No archived runs available" in labels
    wars.brief.unlocked = False
    CW.render(wars, {}, uid=UID)
    assert "Currency Wars is locked" in labels
    with pytest.raises(CardOptionError):
        artwork_groups(wars, run_index=1)
