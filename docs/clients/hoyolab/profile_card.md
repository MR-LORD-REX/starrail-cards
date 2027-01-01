# Owner roster

Draw up to eight owned characters. `start` is the one-based position of the first visible build. An 18-character roster has page starts `1`, `9` and `17`. An empty roster accepts `start=1`.

`profile_characters` lists every build in SDK order. `navigation.character_ids` lists the visible ones. Follow [`navigation.next_start`](../../models/navigation.md#rosternavigation) or [replay the roster](../../guides/replay.md) to draw the next page. For a single build, use [`character_card`](character_card.md).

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
        result = await cards.profile_card(uid, private_cookies=owner, start=1)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-profile.png")


asyncio.run(main())
```

## Output

The method returns [`ProfileCardResult[OwnedCharacters]`](../../models/results.md#profilecardresult). Set `need_data=True` to retain the original [`OwnedCharacters`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/characters/#hoyo.games.hsr.models.characters.OwnedCharacters) from [`fetch_characters`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`ProfileOptions`](../../models/options.md#profileoptions) with `render_from_data`.

[![First roster page with eight builds and position in the full roster](../../examples/hoyolab-profile.jpg)](../../examples/hoyolab-profile.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.profile_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
