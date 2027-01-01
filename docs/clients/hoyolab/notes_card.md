# Real-time notes

Show Trailblaze Power, reserved power, Daily Training and weekly counters. Recovery is calculated from the provider's `observed_at` timestamp and durations.

The reserve has its own full flag. Regular power being full says nothing about the reserve. An image is a snapshot, so request fresh data when the display needs to change.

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
        result = await cards.notes_card(uid, private_cookies=owner)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-notes.png")


asyncio.run(main())
```

## Output

The method returns [`CardResult[Notes]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`Notes`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/progress/#hoyo.games.hsr.models.notes.Notes) from [`fetch_notes`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`CardOptions`](../../models/options.md#cardoptions) with `render_from_data`.

[![Daily counters with regular and reserved Trailblaze Power](../../examples/hoyolab-notes.jpg)](../../examples/hoyolab-notes.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.notes_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
