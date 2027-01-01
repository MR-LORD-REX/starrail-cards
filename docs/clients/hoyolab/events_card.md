# Event calendar

List ongoing and upcoming events, rewards and countdowns. The default image hides owner progress. Set `personal=True` to display the progress fields HoYoLAB supplies.

An unused bonus allowance alone does not establish completion. A missing progress value and a reported zero are distinct. [Replay the same response](../../guides/replay.md) to compare both views.

## Example

**Calendar access.** The script uses the [configured general account](../../getting-started/accounts.md). For a different role, provide matching `private_cookies` plus `uid` or a game UID on the credentials.

```python
import asyncio
from contextlib import closing

from starrail_cards import HoyolabCards


async def main() -> None:
    async with HoyolabCards() as cards:
        result = await cards.events_card()
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-events.png")


asyncio.run(main())
```

## Output

The method returns [`CardResult[Events]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`Events`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/calendar/#hoyo.games.hsr.models.calendar.Events) from [`fetch_events`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`ScheduleOptions`](../../models/options.md#scheduleoptions) with `render_from_data`.

### Public view

[![Event windows and rewards without progress](../../examples/hoyolab-events.jpg)](../../examples/hoyolab-events.jpg){ .card-preview }

### Personal view

[![Personal event calendar with reward counters and progress bars](../../examples/hoyolab-events-personal.jpg){ loading=lazy }](../../examples/hoyolab-events-personal.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.events_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
