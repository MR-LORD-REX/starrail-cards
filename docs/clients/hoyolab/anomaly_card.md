# Anomaly Arbitration

Render the first record from the current Anomaly response. Totals and encounters refer to that record. The provider may include the player's role and nickname. A returned role takes precedence over the fallback UID in a replay.

This endpoint has no `schedule` or `need_all` argument. Unplayed encounters can appear alongside completed ones.

## Example

**Public record.** Set up a [general account](../../getting-started/accounts.md) and enter the target game UID. The player’s HoYoLAB visibility settings apply. A per-call `private_cookies` override is optional.

```python
import asyncio
from contextlib import closing

from starrail_cards import HoyolabCards


async def main(uid: str) -> None:
    async with HoyolabCards() as cards:
        result = await cards.anomaly_card(uid)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-anomaly.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Output

The method returns [`CardResult[AnomalyRecords]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`AnomalyRecords`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/endgame/#hoyo.games.hsr.models.endgame.AnomalyRecords) from [`fetch_anomaly`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`BattleOptions`](../../models/options.md#battleoptions) with `render_from_data`.

[![Anomaly Arbitration knights and final boss with challenge results](../../examples/hoyolab-anomaly.jpg)](../../examples/hoyolab-anomaly.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.anomaly_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
