# Navigation and replay

A roster, Currency Wars archive or exploration result already includes the IDs and positions needed to build controls. There are two ways to request a different view.

| Approach | When to use it |
| --- | --- |
| Call the same client method again | Ask for the latest data available through the SDK's response cache. Owner calls still need matching credentials. |
| Set `need_data=True` and reuse `result.data` | Keep all views tied to one snapshot. `render_from_data` can download missing artwork or request an explicitly enabled score. |

For a render with **no network access**, use [`render`](offline.md) instead. Treat retained data as [private](privacy.md), even if a view hides progress.

## Page through a roster

The first window starts at `1` and contains up to eight characters. Use the returned `next_start` to handle a short final page. This helper draws every page from a single SDK response. The caller supplies a configured client and matching owner.

```python
import asyncio
from contextlib import closing

from hoyo import Credentials

from starrail_cards import HoyolabCards, ProfileOptions, render_from_data


async def save_roster(cards: HoyolabCards, uid: str, owner: Credentials) -> None:
    page = await cards.profile_card(uid, private_cookies=owner, need_data=True)
    roster = page.data
    while True:
        nav = page.navigation
        with closing(page.card) as image:
            if nav is None:
                return
            await asyncio.to_thread(image.save, f"roster-{nav.start}.png")
        if nav.next_start is None or roster is None:
            return
        page = await render_from_data(
            roster, options=ProfileOptions(start=nav.next_start), cache=cards.cache
        )
```

`page.profile_characters` includes every ID and name. [`nav.character_ids`](../models/navigation.md#rosternavigation) describes only the page you drew. An Enka profile has no page navigation.

## Select a Currency Wars run

The archive starts at index `0`. Check `is not None` on adjacent indices because `0` is a valid previous position. An empty archive has count `0` and accepts only index `0`. The SDK record can omit the target UID, so supply it in [`BattleOptions`](../models/options.md#battleoptions).

```python
from starrail_cards import BattleOptions, HoyolabCards, render_from_data


async def second_run(cards: HoyolabCards, uid: str):
    first = await cards.cw_card(uid, need_data=True)
    first.card.close()
    index = first.navigation.next_index
    if index is None or first.data is None:
        return None
    return await render_from_data(
        first.data, options=BattleOptions(uid=uid, run_index=index), cache=cards.cache
    )
```

## Select a world

Use an ID from the overview's `worlds` list. Retain that list if your UI shows localized names on a detail view. A detail returns `worlds=[]` and keeps the IDs in `navigation.world_ids`.

```python
from hoyo import Credentials

from starrail_cards import ExplorationOptions, HoyolabCards, render_from_data


async def first_world(cards: HoyolabCards, uid: str, owner: Credentials):
    overview = await cards.exploration_card(uid, private_cookies=owner, need_data=True)
    overview.card.close()
    if overview.data is None or not overview.worlds:
        return None
    return await render_from_data(
        overview.data,
        options=ExplorationOptions(world_id=overview.worlds[0].id),
        cache=cards.cache,
    )
```

Both helpers return a result or `None`. Close the returned image after use. With event and endgame calendars, request `need_data=True` on the public view, then pass `ScheduleOptions(personal=True)` to render the account view from the same response.

## Replay API

::: starrail_cards.pipeline.render_from_data
