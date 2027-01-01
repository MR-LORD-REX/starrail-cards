# Starrail Cards

[Documentation](https://mr-lord-rex.github.io/starrail-cards/) · [Card gallery](https://mr-lord-rex.github.io/starrail-cards/examples/)

Render Honkai: Star Rail profiles and builds as Pillow images with Python.

## Installation

```sh
pip install starrail-cards
```

Requires Python 3.11 or newer.

## Simple example

Render one card from a public Enka showcase. Enter a game UID that has a
visible showcase.

```python
import asyncio
from contextlib import closing

from starrail_cards import StarrailCards


async def main(uid: str) -> None:
    async with StarrailCards.EnkaCards(lang="en") as cards:
        result = await cards.profile_card(uid)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "profile.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Providers

| Provider | Methods | Access |
| --- | --- | --- |
| `EnkaCards` | `profile_card`, `character_card` | Public showcase and featured builds |
| `HoyolabCards` | `info_card`, `banners_card`, `events_card`, `endgame_card`, `moc_card`, `pf_card`, `shadow_card`, `anomaly_card`, `cw_card` | Public records and schedules |
| `HoyolabCards` | `profile_card`, `character_card`, `notes_card`, `achievements_card`, `exploration_card` | Owner data with matching account credentials |

## Credits

Public showcase and character data tables are provided by
[Enka.Network](https://enka.network/).

Official game data and HoYoLAB account
services are provided by [HoYoverse](https://www.hoyolab.com/home).

Honkai: Star Rail, its characters, artwork and game assets are the property of
HoYoverse and their respective rights holders. Starrail Cards is an independent
community project and is not affiliated with HoYoverse, Enka.Network or
HoYoLAB. Provider names and links are included for attribution.
