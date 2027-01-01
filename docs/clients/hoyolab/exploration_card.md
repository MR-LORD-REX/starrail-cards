# Exploration

Show treasure counts across worlds or select a single world's maps. The overview lists [`worlds`](../../models/navigation.md#world) in SDK order. Use a returned `id` as `world_id`. An unknown ID raises `CardOptionError`.

[Replay](../../guides/replay.md) the full response with `ExplorationOptions(world_id=...)` for a detail card. A detail has an empty `worlds` list and keeps all available IDs in `navigation.world_ids`. World totals and map totals can differ.

## Example

**Owner access.** Use the [matching account](../../getting-started/accounts.md) and supply `private_cookies` on each request. This script reads the owner settings from `.env` or the environment.

```python
import asyncio
import os
from contextlib import closing

from dotenv import load_dotenv
from hoyo import Credentials
from pydantic import SecretStr

from starrail_cards import HoyolabCards


async def main() -> None:
    load_dotenv(".env")
    uid = os.environ["HSR_GAME_UID"]
    owner = Credentials(
        ltoken_v2=SecretStr(os.environ["HOYO_LTOKEN_V2"]),
        ltuid_v2=SecretStr(os.environ["HOYO_LTUID_V2"]),
        game_uid=uid,
    )
    async with HoyolabCards(cookies=owner, env_file=None) as cards:
        result = await cards.exploration_card(uid, private_cookies=owner)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-exploration.png")


asyncio.run(main())
```

## Output

The method returns [`ExplorationCardResult[ExplorationProgress]`](../../models/results.md#explorationcardresult). Set `need_data=True` to retain the original [`ExplorationProgress`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/progress/#hoyo.games.hsr.models.progress.ExplorationProgress) from [`fetch_exploration`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`ExplorationOptions`](../../models/options.md#explorationoptions) with `render_from_data`.

### Overview

[![World overview with unlocked treasures and completed maps](../../examples/hoyolab-exploration.jpg)](../../examples/hoyolab-exploration.jpg){ .card-preview }

### One world

[![Detailed treasure counts for completed and unfinished maps in one world](../../examples/hoyolab-exploration-world.jpg){ loading=lazy }](../../examples/hoyolab-exploration-world.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.exploration_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
