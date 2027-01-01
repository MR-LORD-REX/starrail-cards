"""Scoring stays opt-in, and every client and response keeps its identity."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import hsr_opt
import pytest
from character_fixtures import benchmark_for, enka_build, owner_build
from hsr_opt.models.available_lightcones import LightConeCatalogResponse
from pydantic import ValidationError

from starrail_cards import (
    AssetManager,
    BenchmarkOptions,
    CardOptionError,
    CharacterOptions,
    EnkaCards,
    HoyolabCards,
    render_from_data,
)
from starrail_cards.cards.utils import Canvas

UID = "800000001"


def _scorer(score):
    return SimpleNamespace(
        benchmark=AsyncMock(return_value=score),
        get_available_lightcones=AsyncMock(),
        aclose=AsyncMock(),
    )


@pytest.fixture(autouse=True)
def images(monkeypatch):
    prepare = AsyncMock(return_value={})
    monkeypatch.setattr(AssetManager, "prepare", prepare)
    return prepare


async def test_owned_optimizer_is_created_lazily_and_reused(monkeypatch, images):
    data = enka_build()
    score = benchmark_for(data)
    scorer = _scorer(score)
    factory = Mock(return_value=scorer)
    monkeypatch.setattr(hsr_opt, "Client", factory)
    sdk = SimpleNamespace(lang="en", fetch_character=AsyncMock(return_value=data))
    async with EnkaCards(sdk) as client:
        plain = await client.character_card(UID, 1003)
        assert plain.data is None and plain.benchmark is None
        saved = await client.character_card(
            UID, 1003, benchmark=True, benchmark_result=score, need_data=True,
        )
        assert saved.benchmark is score and saved.data is data
        factory.assert_not_called()
        live = await client.character_card(UID, 1003, benchmark=True)
        assert live.data is None and live.benchmark is None
        assert live.card.tobytes() == saved.card.tobytes()
        await client.character_card(UID, 1003, benchmark=True, template=2)
        scorer.aclose.assert_not_called()
        assert images.await_args.kwargs["revision"] == score.engineRevision
    await client.close()
    scorer.aclose.assert_awaited_once()
    factory.assert_called_once_with()
    assert scorer.benchmark.await_count == 2
    assert scorer.benchmark.await_args.args[0] is data
    scorer.get_available_lightcones.assert_not_called()


async def test_owner_passes_exact_build_and_all_optimizer_overrides():
    data = owner_build()
    original = data.model_copy(deep=True)
    score = benchmark_for(data).model_copy(update={"characterId": "1003b1"})
    scorer = _scorer(score)
    sdk = SimpleNamespace(lang="en", fetch_character=AsyncMock(return_value=data))
    teammates = tuple(
        hsr_opt.ConfiguredTeammate(characterId=str(i), relicSetId=None, ornamentSetId=None)
        for i in (1001, 1002, 1004)
    )
    main = hsr_opt.CustomMain(eidolon=1, lightcone="23000", superimposition=1)
    options = BenchmarkOptions(
        team=teammates, custom_main=main, scoring_mode="dps", engine_character_id="1003b1"
    )
    async with HoyolabCards(sdk, optimizer=scorer) as client:
        result = await client.character_card(
            UID, 1003, private_cookies={}, benchmark=True, benchmark_options=options,
            need_data=True, template=2, show_name=False, show_uid=False,
        )
    assert result.card.size == (1080, 1400)
    assert result.data is data and result.benchmark is score
    assert data == original
    scorer.benchmark.assert_awaited_once_with(
        data, team=teammates, custom_main=main, scoring_mode="dps", engine_character_id="1003b1",
    )
    assert scorer.benchmark.await_args.args[0] is data
    scorer.aclose.assert_not_called()


def test_two_teammates_and_combined_overrides_are_rejected():
    teammate = hsr_opt.ConfiguredTeammate(characterId="1", relicSetId=None, ornamentSetId=None)
    with pytest.raises(ValidationError):
        BenchmarkOptions(team=(teammate, teammate))
    with pytest.raises(ValidationError):
        CharacterOptions(
            benchmark=True, benchmark_result=benchmark_for(enka_build()),
            benchmark_options=BenchmarkOptions(),
        )


@pytest.mark.parametrize("provider", ["enka", "hoyolab"])
async def test_saved_score_must_match_the_requested_build_before_fetch(provider, images):
    data = enka_build() if provider == "enka" else owner_build()
    score = benchmark_for(data)
    other_provider = benchmark_for(owner_build() if provider == "enka" else enka_build())
    sdk = SimpleNamespace(lang="en", fetch_character=AsyncMock(return_value=data))
    scorer = _scorer(score)
    client = EnkaCards if provider == "enka" else HoyolabCards
    kwargs = {} if provider == "enka" else {"private_cookies": {}}
    async with client(sdk, optimizer=scorer) as cards:
        for saved in (
            other_provider,
            score.model_copy(update={"characterId": "1004"}),
            score.model_copy(update={
                "mainCharacterUsed": score.mainCharacterUsed.model_copy(update={"characterId": "1004"})
            }),
        ):
            with pytest.raises(CardOptionError, match="benchmark"):
                await cards.character_card(
                    UID, "1003", **kwargs, benchmark=True, benchmark_result=saved
                )
        wrong_kit = BenchmarkOptions(engine_character_id="1004b1")
        with pytest.raises(CardOptionError, match="engine_character_id"):
            await cards.character_card(UID, 1003, **kwargs, benchmark=True, benchmark_options=wrong_kit)
        with pytest.raises(CardOptionError, match="engine_character_id"):
            await render_from_data(
                data, options=CharacterOptions(benchmark=True, benchmark_options=wrong_kit),
                optimizer=scorer,
            )
    sdk.fetch_character.assert_not_called()
    scorer.benchmark.assert_not_called()
    images.assert_not_called()


@pytest.mark.parametrize("bad", ["provider", "character", "service"])
async def test_mismatched_scores_or_failed_requests_never_fetch_images(images, bad):
    data = enka_build()
    score = benchmark_for(data)
    if bad == "character":
        score = score.model_copy(update={"characterId": "1500"})
    elif bad == "provider":
        score = benchmark_for(owner_build())
    scorer = _scorer(score)
    if bad == "service":
        scorer.benchmark.side_effect = hsr_opt.OptimizerError("offline")
    with pytest.raises(hsr_opt.OptimizerError if bad == "service" else CardOptionError):
        await render_from_data(data, options=CharacterOptions(benchmark=True), optimizer=scorer)
    scorer.benchmark.assert_awaited_once()
    images.assert_not_called()
    scorer.aclose.assert_not_called()


@pytest.mark.parametrize("mismatch", [None, "engineRevision", "dataVersion", "service"])
async def test_replacement_cone_must_match_the_revision_and_data(monkeypatch, mismatch):
    data = enka_build()
    score = benchmark_for(data)
    score.mainCharacterUsed.lightConeId = "23001"
    score.mainCharacterUsed.lightConeIcon = "https://enka.network/ui/hsr/SpriteOutput/other.png"
    catalog = LightConeCatalogResponse.model_validate(
        {
            "engineRevision": score.engineRevision,
            "dataVersion": score.dataVersion,
            "includeBeta": True,
            "lightCones": [{
                "id": "23001", "name": "Sunlit Garden", "icon": "sprite", "rarity": 4,
                "path": {"id": "1", "name": "Path", "icon": "icon"}, "unreleased": False,
            }],
        }
    )
    scorer = _scorer(score)
    if mismatch == "service":
        scorer.get_available_lightcones.side_effect = hsr_opt.OptimizerError("offline")
    elif mismatch:
        catalog = catalog.model_copy(update={mismatch: "stale"})
    scorer.get_available_lightcones.return_value = catalog
    labels = []
    draw = Canvas.text

    def record(canvas, x, y, text, *args, **kwargs):
        labels.append(text)
        return draw(canvas, x, y, text, *args, **kwargs)

    monkeypatch.setattr(Canvas, "text", record)
    await render_from_data(
        data, options=CharacterOptions(benchmark=True, benchmark_result=score), optimizer=scorer
    )
    scorer.get_available_lightcones.assert_awaited_once_with()
    scorer.benchmark.assert_not_called()
    assert ("Sunlit Garden" in labels) is (mismatch is None)
    assert ("Light Cone 23001" in labels) is (mismatch is not None)
