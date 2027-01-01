"""Offline provider contracts, ownership and image/navigation integration."""

import asyncio
import inspect
import json
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from character_fixtures import benchmark_for, enka_build, owner_build
from hoyo import AssetPolicy, Hoyo, Language, Mode, Schedule, Server
from hoyo.games.hsr.models.calendar import EndgameSchedules, Events
from hoyo.games.hsr.models.endgame import AnomalyRecords, CurrencyWars
from PIL import Image, ImageDraw
from test_battle import META, archive, scheduled
from test_calendar import NOW, _activity, _banners, _response, _rotation
from test_personal import _achievements, _exploration, _notes
from test_profile import _overview, _roster, _showcase

import starrail_cards as cards
from starrail_cards import (
    AssetCache,
    BattleOptions,
    CardOptionError,
    ClientClosedError,
    EnkaCards,
    ExplorationOptions,
    HoyolabCards,
    ProfileOptions,
    StarrailCards,
    pipeline,
    render,
    render_from_data,
)

UID = "800000001"
OWNER = {"game_uid": UID}
SERVER = Server.ASIA


@pytest.fixture(autouse=True)
def images(monkeypatch):
    # Tests use actual layout code. Disable only the artwork transport.
    prepare = AsyncMock(return_value={})
    monkeypatch.setattr(cards.AssetManager, "prepare", prepare)
    return prepare


def _sdk(**data):
    return SimpleNamespace(
        lang=Language.ENGLISH,
        close=AsyncMock(),
        **{"fetch_" + name: AsyncMock(return_value=value) for name, value in data.items()},
    )


def _wars():
    return CurrencyWars.model_validate(
        {
            "meta": META,
            "archives": [archive(1), archive(2)],
            "brief": {
                "division": {"name": "Current"}, "season_level": 2,
                "weekly_score": 11, "max_weekly_score": 45,
                "unlocked": True, "has_played": True,
            },
        }
    )


def test_namespace_methods_match_sdk_contracts():
    assert StarrailCards.EnkaCards is EnkaCards
    assert StarrailCards.HoyolabCards is HoyolabCards
    assert HoyolabCards.memory_of_chaos is HoyolabCards.moc_card
    assert HoyolabCards.pure_fiction is HoyolabCards.pf_card
    assert HoyolabCards.apocalyptic_shadow is HoyolabCards.shadow_card
    assert HoyolabCards.currency_war is HoyolabCards.cw_card
    count = 0
    for client, provider in [(EnkaCards, Hoyo.EnkaHSR), (HoyolabCards, Hoyo.HSR)]:
        for name, method in inspect.getmembers(client, inspect.iscoroutinefunction):
            if not name.endswith("_card"):
                continue
            count += 1
            sdk = name.removesuffix("_card")
            if client is HoyolabCards:
                sdk = {"profile": "characters", "endgame": "endgames"}.get(sdk, sdk)
            sdk_params = inspect.signature(getattr(provider, "fetch_" + sdk)).parameters
            args = inspect.signature(method).parameters
            for key, param in sdk_params.items():
                assert param.kind == args[key].kind
                assert (param.default is inspect.Parameter.empty) == (
                    args[key].default is inspect.Parameter.empty
                )
            assert args["template"].default == 1
            assert args["need_data"].default is False
            assert args["need_data"].kind == inspect.Parameter.KEYWORD_ONLY
            assert "Args:" in method.__doc__ and "Returns:" in method.__doc__
    assert count == 16


async def test_enka_showcase_uses_profile_and_keeps_unknown_names():
    data = _showcase()
    sdk = _sdk(profile=data)
    async with StarrailCards.EnkaCards(enka_hsr=sdk) as client:
        result = await client.profile_card(UID)
        assert isinstance(result, cards.ProfileCardResult)
        assert type(result).model_fields["data"].annotation == type(data) | None
        assert result.data is None and result.navigation is None
        assert result.profile_characters == [cards.ProfileCharacter(id=1200, name=None)]
        assert result.card.mode == "RGB"
        assert "card" not in result.model_dump()
    sdk.fetch_profile.assert_awaited_once_with(UID, asset_policy=AssetPolicy.BEST_EFFORT)
    sdk.close.assert_not_called()


async def test_roster_has_full_selection_and_can_replay_last_page(images):
    roster = _roster(18)
    sdk = _sdk(characters=roster)
    async with HoyolabCards(sdk) as client:
        first = await client.profile_card(
            UID, private_cookies=OWNER, server=SERVER, start=9, need_data=True,
        )
        assert first.data is roster
        assert isinstance(first, cards.ProfileCardResult)
        assert type(first).model_fields["data"].annotation == type(roster) | None
        assert first.navigation == cards.RosterNavigation(
            start=9, end=16, total=18, previous_start=1, next_start=17,
            character_ids=list(range(1208, 1216)),
        )
        assert [c.name for c in first.profile_characters] == [c.name for c in roster.characters]
        assert [c.id for c in first.profile_characters] == [c.id for c in roster.characters]
        assert len(images.await_args.args[0]) == 9  # avatar plus eight visible builds
        second = await render_from_data(
            first.data, options=ProfileOptions(start=first.navigation.next_start), cache=client.cache,
        )
        assert second.navigation.previous_start == 9 and second.navigation.next_start is None
        assert second.navigation.character_ids == [1216, 1217]
        assert second.data is None and second.profile_characters == first.profile_characters
        assert len(images.await_args.args[0]) == 3
    sdk.fetch_characters.assert_awaited_once_with(
        UID, private_cookies=OWNER, server=SERVER, asset_policy=AssetPolicy.STRICT,
    )
    sdk.close.assert_not_called()


async def test_exploration_overview_detail_and_offline_agree(images):
    data = _exploration()
    sdk = _sdk(exploration=data)
    async with HoyolabCards(sdk) as client:
        result = await client.exploration_card(UID, private_cookies=OWNER)
        assert isinstance(result, cards.ExplorationCardResult)
        assert type(result).model_fields["data"].annotation == type(data) | None
        assert result.data is None
        assert [(w.id, w.name) for w in result.worlds] == [(601, "First world"), (501, "Second world")]
        assert result.navigation.world_id is None
        detail = await client.exploration_card(
            UID, private_cookies=OWNER, world_id=result.worlds[1].id, need_data=True
        )
    assert detail.data is data
    assert detail.navigation.world_ids == [601, 501]
    assert detail.navigation.world_id == 501 and detail.worlds == []
    assert len(images.await_args.args[0]) == 1
    assert images.await_args.args[0][0][0].endswith("second.png")
    offline = render(data, options=ExplorationOptions(world_id=501))
    assert detail.card.tobytes() == offline.tobytes()
    assert offline is not detail.card


async def test_archive_selection_and_empty_state(images):
    data = _wars()
    sdk = _sdk(cw=data)
    async with HoyolabCards(sdk) as client:
        result = await client.currency_war(UID, run_index=1, need_data=True)
        assert isinstance(result, cards.CurrencyWarsCardResult)
        assert type(result).model_fields["data"].annotation == CurrencyWars | None
        assert result.navigation == cards.RunNavigation(
            run_index=1, count=2, previous_index=0, next_index=None,
        )
        assert result.data is data
        assert all("/2/" in group[0] for group in images.await_args.args[0])
        first = await render_from_data(result.data, options=BattleOptions(uid=UID, run_index=0))
        assert isinstance(first, cards.CurrencyWarsCardResult)
        assert first.data is None and first.navigation.next_index == 1
        sdk.fetch_cw.assert_awaited_once_with(UID, private_cookies=None, server=None)
        sdk.fetch_cw.return_value = data.model_copy(update={"archives": []})
        empty = await client.cw_card(UID)
        assert isinstance(empty, cards.CurrencyWarsCardResult)
        assert empty.navigation.count == 0 and empty.navigation.next_index is None
        assert images.await_args.args[0] == []


async def test_replay_accepts_only_an_already_fetched_response(images):
    fetch = AsyncMock(return_value=_notes())
    with pytest.raises(CardOptionError, match="SDK response"):
        await render_from_data(fetch)
    fetch.assert_not_called()
    images.assert_not_called()


async def test_replay_keeps_missing_progress_distinct_from_zero_and_preserves_extras():
    events = _response(
        Events,
        events=[
            _activity(id=1, current_progress=0, extra_report={"value": 0}),
            _activity(id=2),
        ],
    )
    async with HoyolabCards(_sdk(events=events)) as client:
        owner = await client.events_card(personal=True, need_data=True)
    serialized = json.loads(owner.model_dump_json(round_trip=True, exclude_unset=True))
    assert "card" not in serialized
    restored = Events.model_validate(serialized["data"])
    zero, missing = restored.events
    assert "current_progress" in zero.model_fields_set and zero.current_progress == 0
    assert "current_progress" not in missing.model_fields_set
    assert zero.model_extra == {"extra_report": {"value": 0}}
    replay = await render_from_data(restored, options=cards.ScheduleOptions(personal=True))
    public = await render_from_data(restored)
    assert replay.card.tobytes() == owner.card.tobytes()
    assert public.card.tobytes() != owner.card.tobytes()
    assert public.data is replay.data is None


@pytest.mark.parametrize(
    "method, fetch, data, kwargs, render_options",
    [
        ("info", "info", _overview(), {"schedule": Schedule.PREVIOUS, "strict": True}, {}),
        ("notes", "notes", _notes(), {}, {}),
        ("achievements", "achievements", _achievements(), {}, {}),
        ("banners", "banners", _banners(), {}, {"now": NOW}),
        ("events", "events", _response(Events, events=[_activity()]), {}, {"personal": True}),
        ("endgame", "endgames", _response(EndgameSchedules, schedules=[_rotation()]), {}, {"personal": True}),
        ("moc", "moc", scheduled(Mode.MOC), {"schedule": Schedule.PREVIOUS, "need_all": False}, {}),
        ("pf", "pf", scheduled(Mode.PURE_FICTION), {"schedule": Schedule.CURRENT, "need_all": True}, {}),
        ("shadow", "shadow", scheduled(Mode.SHADOW), {"schedule": Schedule.CURRENT, "need_all": True}, {}),
        ("anomaly", "anomaly", AnomalyRecords.model_validate({"meta": META, "records": []}), {}, {}),
    ],
)
async def test_all_other_hoyolab_methods(monkeypatch, method, fetch, data, kwargs, render_options):
    sdk = _sdk(**{fetch: data})
    stamps = []
    draw = ImageDraw.ImageDraw.text

    def record(self, xy, text, *args, **settings):
        if text == "starrail-cards":
            stamps.append(settings["font"].getname())
        return draw(self, xy, text, *args, **settings)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", record)
    positional = (UID,)
    if method in {"banners", "events", "endgame"}:
        positional = ()
        kwargs = {**kwargs, "uid": UID}
    overrides = {} if method in {"pf", "shadow"} else kwargs
    async with HoyolabCards(sdk) as client:
        result = await getattr(client, method + "_card")(
            *positional, **overrides, **render_options, private_cookies=OWNER, server=SERVER,
            need_data=True,
        )
    getattr(sdk, "fetch_" + fetch).assert_awaited_once_with(
        *positional, **kwargs, private_cookies=OWNER, server=SERVER,
    )
    assert result.data is data and result.benchmark is None and result.navigation is None
    assert type(result).model_fields["data"].annotation == type(data) | None
    assert isinstance(result.card, Image.Image) and result.card.mode == "RGB"
    assert stamps == [("DIN", "Bold")]


@pytest.mark.parametrize("build, cls", [(enka_build, EnkaCards), (owner_build, HoyolabCards)])
async def test_character_controls_do_not_filter_returned_build(build, cls, images):
    data = build()
    sdk = _sdk(character=data)
    kwargs = {} if cls is EnkaCards else {"server": SERVER, "private_cookies": OWNER}
    art = Image.new("RGB", (20, 30), "teal")
    async with cls(sdk) as client:
        result = await client.character_card(
            UID, data.character.id, **kwargs, template=2, artwork=art, center=(0, 5),
            show_name=False, show_uid=False, need_data=True, asset_policy=AssetPolicy.BEST_EFFORT,
        )
    sdk.fetch_character.assert_awaited_once_with(
        UID, data.character.id, **kwargs, asset_policy=AssetPolicy.BEST_EFFORT,
    )
    assert result.data is data and result.card.size == (1080, 1280)
    assert data.uid == UID and data.player.nickname
    assert result.benchmark is None
    assert (data.character.icon.gacha,) not in images.await_args.args[0]


async def test_invalid_inputs_fail_before_the_provider_or_artwork(images):
    sdk = _sdk(character=enka_build(), characters=_roster(), cw=_wars(), exploration=_exploration())
    art = Image.new("RGB", (40, 20))
    art.getexif()[274] = 6
    async with HoyolabCards(sdk) as client:
        for args in (
            {"template": 0}, {"template": True}, {"show_uid": "yes"}, {"need_data": 1},
            {"center": (5, 6)}, {"artwork": art, "center": (25, 10)},
            {"artwork": art, "center": (True, 2)}, {"benchmark_options": cards.BenchmarkOptions()},
            {"benchmark_result": benchmark_for(enka_build())},
        ):
            with pytest.raises(CardOptionError):
                await client.character_card(UID, 1003, private_cookies=OWNER, **args)
        sdk.fetch_character.assert_not_called()
        with pytest.raises(CardOptionError):
            await client.cw_card(UID, run_index=-1)
        sdk.fetch_cw.assert_not_called()
        with pytest.raises(CardOptionError):
            await client.profile_card(UID, private_cookies=OWNER, template=2)
        sdk.fetch_characters.assert_not_called()
        with pytest.raises(CardOptionError):
            await client.profile_card(UID, private_cookies=OWNER, start=11)
        with pytest.raises(CardOptionError):
            await client.cw_card(UID, run_index=2)
        with pytest.raises(CardOptionError):
            await client.exploration_card(UID, private_cookies=OWNER, world_id=999)
    images.assert_not_called()


async def test_invalid_provider_options_never_trigger_a_network_request(images):
    sdk = _sdk(profile=None, characters=None, character=None, info=None, moc=None, pf=None, shadow=None)
    async with EnkaCards(sdk) as enka, HoyolabCards(sdk) as hoyolab:
        for client, kwargs in ((enka, {}), (hoyolab, {"private_cookies": OWNER})):
            with pytest.raises(CardOptionError, match="asset_policy"):
                await client.profile_card(UID, asset_policy="invalid", **kwargs)
            with pytest.raises(CardOptionError, match="asset_policy"):
                await client.character_card(UID, 1003, asset_policy="invalid", **kwargs)
        with pytest.raises(CardOptionError, match="strict"):
            await hoyolab.info_card(UID, strict="false")
        for method in (hoyolab.info_card, hoyolab.moc_card, hoyolab.pf_card, hoyolab.shadow_card):
            with pytest.raises(CardOptionError, match="schedule"):
                await method(UID, schedule="invalid")
        for method in (hoyolab.moc_card, hoyolab.pf_card, hoyolab.shadow_card):
            with pytest.raises(CardOptionError, match="need_all"):
                await method(UID, need_all=1)
    for name, call in vars(sdk).items():
        if name.startswith("fetch_"):
            call.assert_not_called()
    images.assert_not_called()


def test_injected_configuration_is_preserved():
    sdk = _sdk()
    sdk.lang = Language.parse("ja")
    assert EnkaCards(sdk).lang == sdk.lang
    assert HoyolabCards(sdk, lang="ja-jp").hsr is sdk
    with pytest.raises(CardOptionError):
        EnkaCards(sdk, lang="ko")
    for kwargs in ({"cookies": OWNER}, {"game_uid": UID}, {"env_file": "custom"}, {"server": SERVER}):
        with pytest.raises(CardOptionError):
            HoyolabCards(sdk, **kwargs)


async def test_owned_client_lifecycle_and_injected_cache(monkeypatch, tmp_path):
    cache = AssetCache(tmp_path)
    public, owner = _sdk(), _sdk()
    enka = Mock(return_value=public)
    hoyolab = Mock(return_value=owner)
    monkeypatch.setattr(Hoyo, "EnkaHSR", enka)
    monkeypatch.setattr(Hoyo, "HSR", hoyolab)
    async with StarrailCards.EnkaCards(cache=cache) as first:
        assert first.cache is cache and first.enka_hsr is public
        hoyolab.assert_not_called()
    await first.close()
    enka.assert_called_once_with(lang=Language.ENGLISH)
    public.close.assert_awaited_once()
    async with StarrailCards.HoyolabCards(
        cookies=OWNER, game_uid=UID, env_file=None, lang="ja", cache=cache
    ) as second:
        assert second.cache is cache and second.hsr is owner
    await second.close()
    hoyolab.assert_called_once_with(
        cookies=OWNER, game_uid=UID, server=None, env_file=None, lang=Language.parse("ja"),
    )
    owner.close.assert_awaited_once()


async def test_close_waits_for_active_card_and_rejects_later_work():
    started, finish = asyncio.Event(), asyncio.Event()

    async def delayed(*args, **kwargs):
        started.set()
        await finish.wait()
        return _showcase()

    client = EnkaCards(_sdk(profile=None))
    client.enka_hsr.fetch_profile.side_effect = delayed
    task = asyncio.create_task(client.profile_card(UID))
    await asyncio.wait_for(started.wait(), 5)
    closing = asyncio.create_task(client.close())
    await asyncio.sleep(0)
    assert not closing.done()
    with pytest.raises(ClientClosedError):
        await client.profile_card(UID)
    finish.set()
    assert (await task).profile_characters
    await closing
    with pytest.raises(ClientClosedError):
        async with client:
            pytest.fail("A closed client cannot be reused.")


async def test_rendering_uses_a_bounded_worker_pool_and_keeps_loop_responsive(monkeypatch):
    main = threading.get_ident()
    waiting = asyncio.Event()
    loop = asyncio.get_running_loop()
    gate = threading.Event()
    lock = threading.Lock()
    active = maximum = 0

    def draw(*args):
        nonlocal active, maximum
        assert threading.get_ident() != main
        with lock:
            active += 1
            maximum = max(maximum, active)
            if active == 2:
                loop.call_soon_threadsafe(waiting.set)
        assert gate.wait(5)
        with lock:
            active -= 1
        return Image.new("RGB", (5, 5))

    monkeypatch.setattr(pipeline, "_draw", draw)
    tasks = [asyncio.create_task(render_from_data(_notes())) for _ in range(5)]
    try:
        await asyncio.wait_for(waiting.wait(), 5)
        await asyncio.sleep(0)
        assert not any(t.done() for t in tasks)
    finally:
        gate.set()
    await asyncio.gather(*tasks)
    assert maximum == 2


@pytest.mark.parametrize("stage", ["_validate_artwork", "_draw"])
async def test_cancelled_card_waits_for_pillow_to_release_caller_art(monkeypatch, stage):
    started = asyncio.Event()
    release = threading.Event()
    finished = threading.Event()
    loop = asyncio.get_running_loop()

    def blocked(*args):
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        finished.set()
        if stage == "_draw":
            return Image.new("RGB", (1, 1))

    monkeypatch.setattr(pipeline, stage, blocked)
    sdk = _sdk(character=enka_build())
    async with EnkaCards(sdk) as client, asyncio.timeout(10):
        art = Image.new("RGB", (10, 10))
        request = asyncio.create_task(client.character_card(UID, 1003, artwork=art))
        await started.wait()
        try:
            request.cancel()
            await asyncio.sleep(0)
            closing = asyncio.create_task(client.close())
            request.cancel()
            await asyncio.sleep(0)
            assert not request.done() and not closing.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await request
        assert finished.is_set()
        await closing
        if stage == "_validate_artwork":
            sdk.fetch_character.assert_not_called()


async def test_sdk_errors_are_original_and_never_rendered(images):
    sdk = _sdk(profile=None)
    error = RuntimeError("synthetic provider error")
    sdk.fetch_profile.side_effect = error
    async with EnkaCards(sdk) as client:
        with pytest.raises(RuntimeError) as caught:
            await client.profile_card(UID)
    assert caught.value is error
    images.assert_not_called()
