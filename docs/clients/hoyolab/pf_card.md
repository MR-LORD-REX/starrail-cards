# Pure Fiction

Display reported node scores, teams and buffs for the selected rotation. The card keeps a third node when supplied and preserves explicit zeroes.

`need_all=True` requests played floors. A summary-only response can omit individual lineups. Use `schedule=Schedule.PREVIOUS` for the preceding period.

## Example

**Public record.** Set up a [general account](../../getting-started/accounts.md) and enter the target game UID. The player’s HoYoLAB visibility settings apply. A per-call `private_cookies` override is optional.

**Alias** · `HoyolabCards.pure_fiction` uses the same signature and makes one request to the same SDK method.

```python
import asyncio
from contextlib import closing

from starrail_cards import HoyolabCards


async def main(uid: str) -> None:
    async with HoyolabCards() as cards:
        result = await cards.pf_card(uid)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-pf.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Output

The method returns [`CardResult[EndgameRecord]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`EndgameRecord`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/endgame/#hoyo.games.hsr.models.endgame.EndgameRecord) from [`fetch_pf`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`BattleOptions`](../../models/options.md#battleoptions) with `render_from_data`.

[![Pure Fiction scores, node buffs and team lineups](../../examples/hoyolab-pf.jpg)](../../examples/hoyolab-pf.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.pf_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
