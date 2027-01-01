# Warp schedule

Group character and Light Cone banners by game version and exact start and end times. The default clock is `server_time`. To compare the reported windows against a fixed instant, pass a timezone-aware `datetime` as `now=`.

The clock changes classification and countdowns for the returned windows. The SDK still fetches the available schedule for the selected account and region.

## Example

**Calendar access.** The script uses the [configured general account](../../getting-started/accounts.md). For a different role, provide matching `private_cookies` plus `uid` or a game UID on the credentials.

```python
import asyncio
from contextlib import closing

from starrail_cards import HoyolabCards


async def main() -> None:
    async with HoyolabCards() as cards:
        result = await cards.banners_card()
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-banners.png")


asyncio.run(main())
```

## Output

The method returns [`CardResult[Banners]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`Banners`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/calendar/#hoyo.games.hsr.models.calendar.Banners) from [`fetch_banners`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`BannerOptions`](../../models/options.md#banneroptions) with `render_from_data`.

[![Character and Light Cone banners grouped by time window](../../examples/hoyolab-banners.jpg)](../../examples/hoyolab-banners.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.banners_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
