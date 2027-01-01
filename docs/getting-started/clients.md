# Borrow an SDK client

Use an existing `hoyo-py` client to share its session, response cache and metadata. The card client adopts its language. Pass any SDK configuration when constructing the SDK instance. A conflicting language, separate account settings or a custom environment path on the wrapper raises `CardOptionError`.

## Enka

```python
import asyncio
from contextlib import closing

from hoyo import Hoyo

from starrail_cards import AssetCache, EnkaCards


async def main(uid: str) -> None:
    cache = AssetCache()
    async with Hoyo.EnkaHSR(lang="ja") as sdk:
        async with EnkaCards(enka_hsr=sdk, cache=cache) as cards:
            showcase = await cards.profile_card(uid)
        with closing(showcase.card) as image:
            await asyncio.to_thread(image.save, "showcase-ja.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## HoYoLAB

With [general account settings](accounts.md) available, pass an `HSRClient` as `hsr=`. Owner methods still require `private_cookies=`.

```python
import asyncio
from contextlib import closing

from hoyo import Hoyo

from starrail_cards import StarrailCards


async def main() -> None:
    async with Hoyo.HSR(lang="en") as sdk:
        async with StarrailCards.HoyolabCards(hsr=sdk) as cards:
            result = await cards.banners_card()
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "banners.png")


asyncio.run(main())
```

## Who closes each resource

| Resource | Lifetime |
| --- | --- |
| SDK created by the wrapper | The wrapper closes it after outstanding work finishes. |
| Borrowed `enka_hsr` or `hsr` | The application calls `await sdk.close()` or exits the outer context. |
| Optional borrowed `hsr_opt.Client` | The application calls `await optimizer.aclose()` after use. An internally created optimizer closes with the wrapper. |
| [AssetCache](../guides/cache.md) | May be shared by multiple clients. It owns no HTTP session. |
| [Result image](../models/results.md) | Belongs to the caller. It stays usable after client shutdown. |

Create each client on the event loop where you use it. See [errors and cleanup](../guides/lifecycle.md) for long-running services.
