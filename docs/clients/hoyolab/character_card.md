# Owner character

Draw a detailed build with the owner's preferred stats. The example uses [the roster](profile_card.md) to choose a character. When you already have an exact ID or form ID, call `character_card` directly.

Both [orientations](../../guides/artwork.md) accept a custom image and independent nickname and UID switches. Request [benchmark scoring](../../guides/scoring.md) explicitly. The build in `data` remains private even if the card hides the player's identity.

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
        profile = await cards.profile_card(uid, private_cookies=owner)
        profile.card.close()
        if not profile.profile_characters:
            return
        character_id = profile.profile_characters[0].id
        result = await cards.character_card(
            uid, character_id, private_cookies=owner,
            show_name=False, show_uid=False,
        )
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-character.png")


asyncio.run(main())
```

## Output

The method returns [`CardResult[OwnedCharacter]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`OwnedCharacter`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/characters/#hoyo.games.hsr.models.characters.OwnedCharacter) from [`fetch_character`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`CharacterOptions`](../../models/options.md#characteroptions) with `render_from_data`.

### Landscape

[![Landscape owner build with preferred stats and traces](../../examples/hoyolab-character.jpg)](../../examples/hoyolab-character.jpg){ .card-preview .landscape }

### Portrait

[![Portrait owner build with preferred stats and relic rolls](../../examples/hoyolab-character-portrait.jpg){ loading=lazy }](../../examples/hoyolab-character-portrait.jpg){ .card-preview }

### Landscape with benchmark

[![Landscape optimizer comparison with team lineup](../../examples/hoyolab-character-benchmark.jpg){ loading=lazy }](../../examples/hoyolab-character-benchmark.jpg){ .card-preview .landscape }

### Portrait with benchmark

[![Portrait team benchmark and relic scores](../../examples/hoyolab-character-portrait-benchmark.jpg){ loading=lazy }](../../examples/hoyolab-character-portrait-benchmark.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.character_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
