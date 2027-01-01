# Enka showcase

Show the public profile and the builds the player has chosen to feature. The compact showcase uses `AssetPolicy.BEST_EFFORT`, so a missing localized name can be `None`.

Use `profile_characters` to select an exact ID for [a featured build](character_card.md). The list keeps the provider's order even with `need_data=False`. An empty list means there is no build to select.

## Example

**Public Enka showcase.** Enter a game UID with visible featured characters. No cookies are required.

```python
import asyncio
from contextlib import closing

from starrail_cards import EnkaCards


async def main(uid: str) -> None:
    async with EnkaCards() as cards:
        result = await cards.profile_card(uid)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "enka-profile.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Output

The method returns [`ProfileCardResult[EnkaProfile]`](../../models/results.md#profilecardresult). Set `need_data=True` to retain the original [`EnkaProfile`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/profile/#hoyo.games.hsr.models.profile.EnkaProfile) from [`fetch_profile`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/enka/). For a second view, use [`CardOptions`](../../models/options.md#cardoptions) with `render_from_data`.

[![Featured characters and account statistics on the public showcase](../../examples/enka-profile.jpg)](../../examples/enka-profile.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.enka.EnkaCards.profile_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
