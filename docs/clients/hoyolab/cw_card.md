# Currency Wars

Draw one run, including its lineup, damage statistics and bonuses when present. `run_index=0` requests the first archive. With no runs, index zero draws an empty state. An unavailable index raises `CardOptionError`.

Check [`navigation.count`](../../models/navigation.md#runnavigation) and the adjacent indices before showing run controls. [Reuse the archive](../../guides/replay.md) to change views. This endpoint does not use `schedule` or `need_all`.

## Example

**Public record.** Set up a [general account](../../getting-started/accounts.md) and enter the target game UID. The player’s HoYoLAB visibility settings apply. A per-call `private_cookies` override is optional.

**Alias** · `HoyolabCards.currency_war` uses the same signature and makes one request to the same SDK method.

```python
import asyncio
from contextlib import closing

from starrail_cards import HoyolabCards


async def main(uid: str) -> None:
    async with HoyolabCards() as cards:
        result = await cards.cw_card(uid, run_index=0)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-cw.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Output

The method returns [`CurrencyWarsCardResult[CurrencyWars]`](../../models/results.md#currencywarscardresult). Set `need_data=True` to retain the original [`CurrencyWars`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/endgame/#hoyo.games.hsr.models.endgame.CurrencyWars) from [`fetch_cw`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`BattleOptions`](../../models/options.md#battleoptions) with `render_from_data`.

[![Currency Wars lineup, damage totals, bonds and bonuses](../../examples/hoyolab-cw.jpg)](../../examples/hoyolab-cw.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.cw_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
