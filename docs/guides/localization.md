# Languages and time

Pass `lang=` when constructing a client. A new client defaults to English. When [borrowing a client](../getting-started/clients.md), use its language or omit `lang`. The SDK accepts `hoyo.Language` values and recognized language strings. An unsupported code raises `ConfigurationError`.

```python
import asyncio
from contextlib import closing

from starrail_cards import EnkaCards


async def save_showcase(uid: str, language: str) -> None:
    async with EnkaCards(lang=language) as cards:
        result = await cards.profile_card(uid)
    with closing(result.card) as image:
        await asyncio.to_thread(image.save, f"profile-{language}.png")


async def main(uid: str) -> None:
    await asyncio.gather(save_showcase(uid, "en"), save_showcase(uid, "ja"))


asyncio.run(main(input("Game UID: ").strip()))
```

## Supported language keys

| Language | Key | Language | Key |
| --- | --- | --- | --- |
| English | `en` | Japanese | `ja` |
| German | `de` | Korean | `ko` |
| Spanish | `es` | Chinese, simplified | `zh-cn` |
| French | `fr` | Chinese, traditional | `zh-tw` |
| Portuguese | `pt` | Thai | `th` |
| Russian | `ru` | Vietnamese | `vi` |
| Indonesian | `id` | | |

The renderer reads `data.meta.language`. Each render has its own language context, including worker threads. Bundled fonts cover the supported scripts and regional CJK faces. A missing label falls back to its English text. The `starrail-cards` watermark stays in English.

Player text and provider-supplied names and descriptions retain their source language. To obtain translated game content, fetch a new response with the desired client language. Changing a snapshot's metadata alone cannot translate that content.

## Which clock the card uses

| Card | Clock |
| --- | --- |
| [Banners](../clients/hoyolab/banners_card.md) | Provider `server_time` unless you pass a timezone-aware `now`. |
| [Events](../clients/hoyolab/events_card.md) and [rotations](../clients/hoyolab/endgame_card.md) | Server time. A window is ongoing from its start up to, but excluding, its end. The renderer compares instants in UTC. |
| [Battle records](../clients/hoyolab/index.md#battles) | Server-local components supplied by HoYoLAB. The renderer preserves times without an explicit zone. |
| [Real-time notes](../clients/hoyolab/notes_card.md) | Provider `observed_at` and the supplied recovery data. |

Replaying a snapshot preserves its reported time. For a fixed banner preview use [`BannerOptions(now=...)`](../models/options.md#banneroptions).
