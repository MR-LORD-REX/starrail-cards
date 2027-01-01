# Apocalyptic Shadow

Pair the selected period's bosses with its teams and scores. The example requests `Schedule.PREVIOUS`. Omit `schedule` to use the current rotation. An unplayed rotation can still show the announced bosses.

`need_all=True` requests played floors. The renderer keeps the third encounter when HoYoLAB returns one.

## Example

**Public record.** Set up a [general account](../../getting-started/accounts.md) and enter the target game UID. The player’s HoYoLAB visibility settings apply. A per-call `private_cookies` override is optional.

**Alias** · `HoyolabCards.apocalyptic_shadow` uses the same signature and makes one request to the same SDK method.

```python
import asyncio
from contextlib import closing

from hoyo import Schedule

from starrail_cards import HoyolabCards


async def main(uid: str) -> None:
    async with HoyolabCards() as cards:
        result = await cards.shadow_card(uid, schedule=Schedule.PREVIOUS)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-shadow.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Output

The method returns [`CardResult[EndgameRecord]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`EndgameRecord`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/endgame/#hoyo.games.hsr.models.endgame.EndgameRecord) from [`fetch_shadow`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`BattleOptions`](../../models/options.md#battleoptions) with `render_from_data`.

### Previous period

[![Previous rotation with boss portraits and three-node scores](../../examples/hoyolab-shadow-previous.jpg)](../../examples/hoyolab-shadow-previous.jpg){ .card-preview }

### Current period

[![Current rotation with bosses and no battles recorded](../../examples/hoyolab-shadow.jpg){ loading=lazy }](../../examples/hoyolab-shadow.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.shadow_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
