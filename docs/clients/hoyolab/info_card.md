# Account overview

Combine profile totals and challenge summaries in a single card. The SDK can make several requests. With `strict=False`, sections can be unavailable, failed or unplayed. An explicitly reported zero is still a result.

Use `schedule=Schedule.PREVIOUS` for the previous scheduled challenges. Set `strict=True` if the application needs the SDK to raise on missing sections. For a list of builds use [the owner roster](profile_card.md).

## Example

**Public record.** Set up a [general account](../../getting-started/accounts.md) and enter the target game UID. The player’s HoYoLAB visibility settings apply. A per-call `private_cookies` override is optional.

```python
import asyncio
from contextlib import closing

from starrail_cards import HoyolabCards


async def main(uid: str) -> None:
    async with HoyolabCards() as cards:
        result = await cards.info_card(uid)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "hoyolab-info.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Output

The method returns [`CardResult[Info]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`Info`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/profile/#hoyo.games.hsr.models.profile.Info) from [`fetch_info`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/hoyolab/). For a second view, use [`CardOptions`](../../models/options.md#cardoptions) with `render_from_data`.

[![Account totals and availability of each challenge record](../../examples/hoyolab-info.jpg)](../../examples/hoyolab-info.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.hoyolab.HoyolabCards.info_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
