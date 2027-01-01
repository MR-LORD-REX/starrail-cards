# Artwork cache

`AssetCache` stores downloaded public game images and icons. By default it resolves `.starrail_cache` under the working directory when constructed and creates the directory on the first stored download. Use an explicit directory for a service with a read-only application folder.

## Share downloads between clients

```python
import asyncio
from pathlib import Path

from starrail_cards import AssetCache, EnkaCards, HoyolabCards


async def main(uid: str) -> None:
    cache = AssetCache(
        root=Path(".starrail_cache"),
        ttl=24 * 60 * 60,
        max_bytes=256 * 1024 * 1024,
    )
    async with EnkaCards(cache=cache) as enka, HoyolabCards(cache=cache) as hoyo:
        profile = await enka.profile_card(uid)
        profile.card.close()
        schedule = await hoyo.banners_card()
        schedule.card.close()


asyncio.run(main(input("Game UID: ").strip()))
```

This example needs a [configured general account](../getting-started/accounts.md). You can share the same cache with `render_from_data`. The cache survives client shutdown.

| Setting | Default | Behavior |
| --- | --- | --- |
| `root` | `Path.cwd() / ".starrail_cache"` | Resolved once to an absolute path. |
| `ttl` | `604800` seconds | Seven-day fallback when the server supplies no freshness lifetime. Server freshness and `no-store` take precedence. |
| `max_bytes` | `536870912` bytes | 512 MiB disk budget. Set `0` to skip persistent reads and writes. Concurrent requests can still share a download. |

## What is stored

The key includes the full image URL with the original query order, excluding the fragment. Distinct image variants can occupy different entries. Files live under `images/v1/` with SHA-256 filenames. A filename hash does not hide the file contents.

The shared instance combines concurrent requests for an identical image, including requests from separate event loops. A cancelled waiter leaves other requests running. Expired or damaged entries cause another download. A write failure emits a warning and uses bounded in-memory storage.

The game SDK manages its own [response cache](https://mr-lord-rex.github.io/hoyo-py/reference/caching/) and metadata. `AssetCache` excludes account responses, credentials, benchmarks, custom artwork and rendered cards. Turning off disk image caching does not disable SDK caching or network requests. Use [offline rendering](offline.md) to prevent requests during drawing.

## Optional artwork

The built-in asset manager fetches supported public HTTPS artwork with a separate session, validates encoded size and decoded image dimensions and tries alternatives in order. Unavailable art can produce a fallback tile or an empty illustration area. For a custom character splash, provide a [Pillow image](artwork.md).

::: starrail_cards.cache.AssetCache.get_or_fetch

For a custom `fetch` callback, choose a trusted public image source. The callback owns its transport. Return encoded bytes to use the configured fallback lifetime, or `starrail_cards.cache.Download(content=..., max_age=...)` with the remaining lifetime in seconds.

::: starrail_cards.assets_manager.AssetManager.prepare

If you instantiate `AssetManager` directly, call `await manager.close()` after use. Client methods handle their own asset manager lifetime.
