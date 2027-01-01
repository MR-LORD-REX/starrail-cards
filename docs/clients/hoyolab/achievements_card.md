# Achievements

Display achievement medals and progress by series. The medal totals and per-series counts come from separate fields. A series only shows completion when its reported counts support it.

Keep the image and any retained account response scoped to the requesting owner.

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
        result = await cards.achievements_card(uid, private_cookies=owner)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-achievements.png")


asyncio.run(main())
```

## Output

The method returns [`CardResult[AchievementProgress]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`AchievementProgress`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/progress/#hoyo.games.hsr.models.progress.AchievementProgress) from [`fetch_achievements`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`CardOptions`](../../models/options.md#cardoptions) with `render_from_data`.

[![Medal counts and completion bars for each achievement series](../../examples/hoyolab-achievements.jpg)](../../examples/hoyolab-achievements.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.achievements_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
