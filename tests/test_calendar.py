"""Synthetic SDK responses and in-memory artwork for all three calendar layouts."""

from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from hoyo.games.hsr.models.calendar import Banners, EndgameSchedules, Events
from PIL import Image

from starrail_cards.cards.banners import utils as banners
from starrail_cards.cards.banners.template1 import banners as banner_layout
from starrail_cards.cards.endgame_schedule import utils as endgame
from starrail_cards.cards.endgame_schedule.template1.end_sched import (
    render as render_endgame,
)
from starrail_cards.cards.events import utils as events
from starrail_cards.cards.events.template1.events import render as render_events
from starrail_cards.fonts import current_language
from starrail_cards.i18n import catalog

NOW = datetime(2027, 1, 1, tzinfo=UTC)
DAY = timedelta(days=1)
WINDOW = {"starts_at": NOW, "ends_at": NOW + DAY}
CDN = "https://act-webstatic.hoyoverse.com/darkmatter/hkrpg/test/"
PORTRAIT, ICON, REWARD = (CDN + key + ".png" for key in ("portrait", "icon", "reward"))


def _response(model, *, language="en", **fields):
    return model.model_validate(
        {
            "meta": {"provider": "hoyolab", "language": language, "fetched_at": NOW},
            "server_time": NOW,
            **fields,
        }
    )


def _png(color):
    output = BytesIO()
    Image.new("RGBA", (72, 112), color).save(output, "PNG")
    return output.getvalue()


def _banners(language="en"):
    featured = {
        "id": 7,
        "name": "Moon",
        "rarity": 5,
        "icon": ICON,
        "item_avatar_icon_path": PORTRAIT,
        "avatar_base_type": 2,
        "damage_type_name": "Thunder",
    }
    cone = {"id": 7, "name": "Dawn", "rarity": 4, "icon": REWARD}
    first = {"id": 1, "type": "Character", "version": "4.1", "time": WINDOW}
    other_zone = {
        "starts_at": "2027-01-01T08:00:00+08:00",
        "ends_at": "2027-01-02T08:00:00+08:00",
    }
    return _response(
        Banners,
        language=language,
        characters=[
            dict(first, characters=[featured, dict(featured, name="Duplicate")]),
            dict(first, version="4.2", characters=[featured]),
            dict(
                first, time=dict(WINDOW, ends_at=NOW + 2 * DAY), characters=[featured]
            ),
        ],
        light_cones=[
            dict(first, type="LightCone", time=other_zone, light_cones=[cone])
        ],
    )


def _activity(**changes):
    return {
        "id": 10,
        "name": "Moon Festival",
        "type": "ActivityTypeOther",
        "time": WINDOW,
        "total_progress": 7,
        **changes,
    }


def _rotation(**changes):
    return {
        "id": 15,
        "name": "Midnight",
        "mode": "ChallengeTypeStory",
        "time": WINDOW,
        "total_progress": 12,
        "rewards": [{"id": 1, "name": "Jade", "quantity": 900, "icon": REWARD}],
        **changes,
    }


def test_banner_windows_use_version_and_both_utc_instants():
    data = _banners()
    first, second, third = banners.normalize(data).windows
    assert (first.version, second.version, third.version) == ("4.1", "4.2", "4.1")
    assert first.ends_at == second.ends_at < third.ends_at
    assert [item.name for item in first.characters] == ["Moon"]
    assert [item.name for item in first.light_cones] == ["Dawn"]
    assert banners.artwork_groups(data) == [(PORTRAIT, ICON), (REWARD,)]
    assert banner_layout._countdown(first, NOW)[0] == "Ends in 1d 00h"
    assert banner_layout._countdown(first, first.ends_at)[0] == "Ended"
    assert banner_layout._countdown(first, NOW - DAY)[0] == "Starts in 1d 00h"


def test_banner_prefers_portrait_and_respects_locale_and_time_override():
    data = _banners("ja")
    art = {PORTRAIT: _png("red"), ICON: _png("blue")}
    card = banner_layout.render(data, art)
    assert card.width == 960 and card.mode == "RGB"
    assert (
        card.tobytes()
        == banner_layout.render(data, {PORTRAIT: art[PORTRAIT]}).tobytes()
    )
    assert card.tobytes() != banner_layout.render(data, {ICON: art[ICON]}).tobytes()
    assert card.tobytes() != banner_layout.render(data, art, now=NOW + DAY).tobytes()
    english = banner_layout.render(_banners(), art)
    title = (145, 42, 930, 110)
    assert card.crop(title).tobytes() != english.crop(title).tobytes()
    assert current_language() == "en"
    with pytest.raises(ValueError, match="timezone"):
        banner_layout.render(data, {}, now=NOW.replace(tzinfo=None))


def test_event_periods_keep_zero_distinct_from_missing_and_locked_counts():
    data = _response(
        Events,
        language="ja",
        events=[
            _activity(id=1, current_progress=0),
            _activity(id=2),
            _activity(id=3, current_progress=2, show_text=catalog("ja")["Locked"]),
            _activity(id=4, time={"starts_at": NOW - DAY, "ends_at": NOW}),
            _activity(
                id=5,
                time={"starts_at": NOW + DAY, "ends_at": NOW + 2 * DAY},
                current_progress=12,
                total_progress=12,
                drop_multiple=2,
                count_value=12,
                special_reward={"item_id": 0, "icon": REWARD},
            ),
        ],
    )
    rows = events.groups(data, personal=True)
    assert list(rows) == ["Ongoing", "Upcoming", "Ended"]
    zero, missing, locked = rows["Ongoing"]
    assert zero.progress.count == (0, 7)
    assert missing.progress is locked.progress is None
    assert rows["Ended"][0].event.id == 4
    future = rows["Upcoming"][0]
    assert future.chances == 12 and future.progress is None and future.hero is None
    assert events.artwork_groups(data) == [(REWARD,)]


def test_event_special_reward_aliases_merge_without_mutating_the_sdk():
    reward = {"id": 3, "name": "Stars", "icon": ICON}
    event = _activity(
        rewards=[dict(reward, id=2), reward],
        special_reward={"item_id": 3, "num": 10, "rarity": "5"},
    )
    data = _response(Events, events=[event])
    before = data.model_dump(exclude_unset=True)
    (row,) = events.groups(data, personal=False)["Ongoing"]
    assert (row.hero.id, row.hero.quantity, row.hero.rarity) == (3, 10, 5)
    assert [item.id for item in row.rewards] == [2]
    assert events.artwork_groups(data) == [(ICON,)]
    image = render_events(data, {ICON: _png("orange")})
    assert image.width == 960 and image.mode == "RGB"
    assert data.model_dump(exclude_unset=True) == before


def test_events_hide_account_fields_by_default():
    active = _response(Events, events=[_activity(current_progress=0)])
    complete = _response(
        Events,
        events=[_activity(current_progress=7, all_finished=True, show_text="Private")],
    )
    assert render_events(active, {}).tobytes() == render_events(complete, {}).tobytes()
    assert (
        render_events(active, {}, personal=True).tobytes()
        != render_events(complete, {}, personal=True).tobytes()
    )


def test_endgame_rotation_ties_bundles_and_extra_stars():
    story = _rotation(current_progress=11, show_text="11 / 12", extra_progress=1)
    boss = _rotation(id=16, mode="ChallengeTypeBoss", challenge_peak_rank_icon=ICON)
    data = _response(EndgameSchedules, schedules=[story, boss])
    assert endgame.artwork_groups(data) == [(REWARD,)]
    rows = endgame.groups(data, personal=True)["Ongoing"]
    assert [row.schedule.id for row in rows] == [16, 15]
    assert rows[0].progress is None
    assert rows[1].progress == endgame.Progress("", "11/12", True)
    (bundle,) = endgame.reward_groups(rows)
    assert len(bundle.modes) == 2
    changed = _rotation(id=17, rewards=[{"id": 1, "name": "Jade", "quantity": 450}])
    mixed = _response(EndgameSchedules, schedules=[story, changed])
    assert not endgame.reward_groups(endgame.groups(mixed, personal=False)["Ongoing"])


def test_only_personal_rotations_show_extra_star():
    full = _rotation(current_progress=12)
    plain = _response(EndgameSchedules, schedules=[full])
    starred = _response(EndgameSchedules, schedules=[dict(full, extra_progress=1)])
    art = {REWARD: _png("teal")}
    for personal in (False, True):
        before = render_endgame(plain, art, personal=personal)
        after = render_endgame(starred, art, personal=personal)
        assert before.width == 960 and before.mode == "RGB"
        assert (before.tobytes() != after.tobytes()) == personal


def test_empty_and_invalid_schedules():
    assert render_events(_response(Events, events=[]), {}).size == (960, 271)
    assert render_endgame(_response(EndgameSchedules, schedules=[]), {}).size == (
        960,
        266,
    )
    with pytest.raises(ValueError, match="No banner"):
        banners.artwork_groups(_response(Banners, characters=[], light_cones=[]))
    with pytest.raises(ValueError, match="timezone"):
        events.artwork_groups(
            _response(
                Events,
                events=[
                    _activity(time=dict(WINDOW, starts_at=NOW.replace(tzinfo=None)))
                ],
            )
        )
    with pytest.raises(ValueError, match="end after"):
        endgame.artwork_groups(
            _response(
                EndgameSchedules, schedules=[_rotation(time=dict(WINDOW, ends_at=NOW))]
            )
        )
