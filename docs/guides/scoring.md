# Benchmark scoring

By default the character card shows traces. Set `benchmark=True` to replace them with team and benchmark panels. Orientation is independent. The first live score sends the selected build to the external optimizer through [hsr-opt](https://pypi.org/project/hsr-opt/). The SDK redacts player details and UID. Equipment and other build statistics still leave the application.

[![Landscape with optimizer grade, team and damage distribution](../examples/enka-character-benchmark.jpg)](../examples/enka-character-benchmark.jpg){ .card-preview .landscape }

## Score once and draw twice

For the pinned optimizer release, choose a fully equipped character with six five-star relics at +15. Incomplete builds can raise an optimizer error. You can still draw the standard card without scoring.

Ask for `need_data=True` on the first request. `result.data` is the original build. `result.benchmark` is the corresponding `hsr_opt.BenchmarkResponse`. Pass both to [replay](replay.md) to change orientation without a second scoring request.

```python
import asyncio
from contextlib import closing

from starrail_cards import CharacterOptions, EnkaCards, render_from_data


async def save_pair(cards: EnkaCards, uid: str, character_id: int) -> None:
    first = await cards.character_card(
        uid, character_id, benchmark=True, need_data=True,
        show_name=False, show_uid=False,
    )
    with closing(first.card) as landscape:
        await asyncio.to_thread(landscape.save, "landscape.png")
    if first.data is None or first.benchmark is None:
        raise ValueError("This build has no saved benchmark.")
    portrait = await render_from_data(
        first.data,
        cache=cards.cache,
        options=CharacterOptions(
            template=2, benchmark=True, benchmark_result=first.benchmark,
            show_name=False, show_uid=False,
        ),
    )
    with closing(portrait.card) as image:
        await asyncio.to_thread(image.save, "portrait.png")
```

The same pattern works for a [HoYoLAB build](../clients/hoyolab/character_card.md) with `private_cookies` on the first request. The library checks the score's provider and character ID. Keep a score paired with the exact equipment and build snapshot used to obtain it, especially after changing relics.

## Override the optimizer defaults

Use [`BenchmarkOptions`](../models/options.md#benchmarkoptions) on a live request. The optimizer chooses a default team and scoring mode when overrides are absent. The scoring modes are `auto`, `dps`, `buffer`, `heal` and `shield`. Check that the requested character kit supports the choice.

```python
from hsr_opt import ConfiguredTeammate

from starrail_cards import BenchmarkOptions


def with_team(
    first: ConfiguredTeammate,
    second: ConfiguredTeammate,
    third: ConfiguredTeammate,
) -> BenchmarkOptions:
    return BenchmarkOptions(team=(first, second, third), scoring_mode="auto")
```

Pass the result as `benchmark_options=` with `benchmark=True`. To change the main character's Eidolon or Light Cone, supply `custom_main=hsr_opt.CustomMain(...)`. Use `engine_character_id` for an alternate kit of the same character. See the [options table](../models/options.md#benchmarkoptions) for an equipment example.

- Scoring options and a saved score both require `benchmark=True`. They cannot be combined.
- A supplied `benchmark_result` skips scoring. The async renderer can still fetch public artwork and metadata for a replacement Light Cone. It uses the catalog entry only when both engine revision and data version match. Without matching metadata, the panel can fall back to the Light Cone ID.
- [Offline rendering](offline.md) requires a saved score for a benchmark panel. Live service errors propagate as `hsr_opt.OptimizerError`. Handle [errors](lifecycle.md) explicitly if your app should offer an unscored retry.
