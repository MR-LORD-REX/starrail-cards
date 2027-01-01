# Endgame schedule

Show current and upcoming rotations with rewards. `personal=True` includes reported personal results. A separately awarded extra star stays outside the normal completion ratio.

This method reads the calendar. For teams and individual clears, use the [battle methods](index.md#battles).

## Example

**Calendar access.** The script uses the [configured general account](../../getting-started/accounts.md). For a different role, provide matching `private_cookies` plus `uid` or a game UID on the credentials.

```python
import asyncio
from contextlib import closing

from starrail_cards import HoyolabCards


async def main() -> None:
    async with HoyolabCards() as cards:
        result = await cards.endgame_card()
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-endgame.png")


asyncio.run(main())
```

## Output

The method returns [`CardResult[EndgameSchedules]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`EndgameSchedules`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/calendar/#hoyo.games.hsr.models.calendar.EndgameSchedules) from [`fetch_endgames`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`ScheduleOptions`](../../models/options.md#scheduleoptions) with `render_from_data`.

### Public view

[![Upcoming and ongoing endgame rotations with available rewards](../../examples/hoyolab-endgame.jpg)](../../examples/hoyolab-endgame.jpg){ .card-preview }

### Personal view

[![Personal schedule with stars and completion status](../../examples/hoyolab-endgame-personal.jpg){ loading=lazy }](../../examples/hoyolab-endgame-personal.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.endgame_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
