"""Opt-in scoring and revision-matched metadata for replacement equipment."""

from __future__ import annotations

import hsr_opt
from hsr_opt.models.available_lightcones import CatalogLightCone

from .cards.character.utils import Build, check_score, check_score_identity
from .errors import CardOptionError
from .models.options import BenchmarkOptions, CharacterOptions


def _validate_benchmark_target(provider: str, character_id: int, options: CharacterOptions) -> None:
    if options.benchmark_result is not None:
        check_score_identity(provider, character_id, options.benchmark_result)
    if options.benchmark_options is not None:
        kit = options.benchmark_options.engine_character_id
        if kit is not None and str(kit).split("b", 1)[0] != str(character_id):
            raise CardOptionError("engine_character_id belongs to a different character.")


class _Optimizer:
    """Keep one lazy hsr-opt client per card client, or borrow the caller's."""

    def __init__(self, client: hsr_opt.Client | None) -> None:
        self._client = client
        self._owned = client is None

    @property
    def _sdk(self) -> hsr_opt.Client:
        if self._client is None:
            self._client = hsr_opt.Client()
        return self._client

    async def _replacement(
        self, data: Build, score: hsr_opt.BenchmarkResponse
    ) -> CatalogLightCone | None:
        original = data.character.light_cone
        selected = score.mainCharacterUsed.lightConeId
        if selected is None or (original and selected == str(original.id)):
            return None
        try:
            catalog = await self._sdk.get_available_lightcones()
        except hsr_opt.OptimizerError:
            # A valid score is still drawable with a localized Light Cone ID.
            return None
        if (catalog.engineRevision, catalog.dataVersion) != (
            score.engineRevision, score.dataVersion
        ):
            return None
        return next((item for item in catalog.lightCones if item.id == selected), None)

    async def prepare(
        self, data: Build, options: CharacterOptions
    ) -> tuple[CharacterOptions, CatalogLightCone | None]:
        """Resolve the requested benchmark without altering the build or settings.

        Args:
            data: Complete single-character response from either provider.
            options: Settings for one benchmark card.

        Returns:
            Options with a verified score and matching replacement metadata if available.

        Raises:
            CardOptionError: The saved result belongs to another provider or character.
            OptimizerError: The requested live benchmark failed.
        """
        if not options.benchmark:
            return options, None
        score = options.benchmark_result
        if score is None:
            _validate_benchmark_target(data.meta.provider, data.character.id, options)
            settings = options.benchmark_options or BenchmarkOptions()
            score = await self._sdk.benchmark(
                data,
                team=settings.team,
                custom_main=settings.custom_main,
                scoring_mode=settings.scoring_mode,
                engine_character_id=settings.engine_character_id,
            )
        check_score(data, score)
        resolved = options.model_copy(update={"benchmark_result": score, "benchmark_options": None})
        return resolved, await self._replacement(data, score)

    async def close(self) -> None:
        """Close a lazily created optimizer, leaving a borrowed client open."""
        if self._owned and self._client is not None:
            await self._client.aclose()
            self._client = None
