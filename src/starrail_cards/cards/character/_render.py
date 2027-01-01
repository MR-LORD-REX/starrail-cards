"""Shared preparation for the two orientations of a single build."""

from __future__ import annotations

from hsr_opt.models.available_lightcones import CatalogLightCone
from PIL import Image

from ...assets_manager import Artwork
from ...errors import CardOptionError
from ...models.options import CharacterOptions
from ._benchmark import BenchmarkAssets, _prepare_base, overlay_benchmark
from ._layout import _base
from .utils import Build, Record, _build_data, check_score


def _render_character(
    data: Build,
    artwork: Artwork,
    options: CharacterOptions,
    template: int,
    cone: CatalogLightCone | None,
) -> Image.Image:
    if options.template != template:
        raise CardOptionError("The options do not match this orientation.")
    player: Record = {}
    if options.show_name:
        player["nickname"] = data.player.nickname
    if options.show_uid:
        player["uid"] = data.uid

    char = _build_data(data)
    if not options.benchmark:
        return _base(char, player, artwork, options)

    score = options.benchmark_result
    if score is None:
        raise CardOptionError("Offline benchmarking requires benchmark_result.")
    check_score(data, score)
    base = _prepare_base(char, player, artwork, options)
    assets = BenchmarkAssets(
        artwork, cone.name if cone else None, cone.rarity if cone else None
    )
    return overlay_benchmark(base, score, assets)
