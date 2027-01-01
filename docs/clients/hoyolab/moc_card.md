# Memory of Chaos

Show manually played floors and teams for the current or previous rotation. The renderer skips auto-cleared floors and preserves zero-cycle clears and third teams when present.

`need_all=True` asks the SDK for floor details. With `need_all=False` the provider may supply only a summary. Use `schedule=Schedule.PREVIOUS` for the previous rotation.

## Example

**Public record.** Set up a [general account](../../getting-started/accounts.md) and enter the target game UID. The player’s HoYoLAB visibility settings apply. A per-call `private_cookies` override is optional.

**Alias** · `HoyolabCards.memory_of_chaos` uses the same signature and makes one request to the same SDK method.

```python
import asyncio
from contextlib import closing

from starrail_cards import HoyolabCards


async def main(uid: str) -> None:
    async with HoyolabCards() as cards:
        result = await cards.moc_card(uid)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-moc.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Output

The method returns [`CardResult[EndgameRecord]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`EndgameRecord`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/endgame/#hoyo.games.hsr.models.endgame.EndgameRecord) from [`fetch_moc`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`BattleOptions`](../../models/options.md#battleoptions) with `render_from_data`.

[![Memory of Chaos floor results with teams and cycle counts](../../examples/hoyolab-moc.jpg)](../../examples/hoyolab-moc.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.moc_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
