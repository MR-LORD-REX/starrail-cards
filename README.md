# Starrail Cards

Generate Honkai: Star Rail cards in Python from an Enka showcase or HoYoLAB record. Each async call returns one RGB Pillow image. Choose from 13 languages, use your own character artwork, or render another view from the same SDK response.

[Get started](docs/getting-started/index.md) · [Browse the card gallery](docs/examples/index.md) · [Read the API guide](docs/index.md)

## Install from a checkout

Use Python 3.11 or later. From the repository root, run

```sh
python -m pip install -e .
```

The package installs [hoyo-py](https://pypi.org/project/hoyo-py/) for game data and [hsr-opt](https://pypi.org/project/hsr-opt/) for optional scoring. Fonts, layout assets and translations ship in the wheel.

## Render a public build

Enka needs a game UID with a visible showcase. Use the exact character or form ID from the profile.

```python
import asyncio
from contextlib import closing

from starrail_cards import StarrailCards


async def main(uid: str) -> None:
    async with StarrailCards.EnkaCards(lang="en") as cards:
        profile = await cards.profile_card(uid)
        with closing(profile.card) as image:
            await asyncio.to_thread(image.save, "showcase.png")
        if not profile.profile_characters:
            return
        character = profile.profile_characters[0]
        result = await cards.character_card(
            uid, character.id, template=2, show_name=False, show_uid=False
        )
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "build.png")


asyncio.run(main(input("Game UID: ").strip()))
```

![A landscape character card with equipment, stats and traces](docs/examples/enka-character.jpg)

## Choose a provider

| Provider | Access | Cards |
| --- | --- | --- |
| `EnkaCards` | Public showcase | Profile and character |
| `HoyolabCards` | Configured account | Account overview, banners, events, endgame schedule, Memory of Chaos, Pure Fiction, Apocalyptic Shadow, Anomaly Arbitration and Currency Wars |
| `HoyolabCards` | Matching `private_cookies` on each request | Full character roster, owner build, real-time notes, achievements and exploration |

Both classes are also available directly from `starrail_cards`. See [account setup](docs/getting-started/accounts.md) for the difference between a game UID and a HoYoLAB account ID.

- **Characters** use `template=1` for landscape and `template=2` for portrait. Scoring defaults to off. A live `benchmark=True` sends build details to the optimizer with player identity removed by the SDK.
- **Navigation** is available without keeping raw data. Set `need_data=True` to reuse a response with `await render_from_data(...)`. For fully offline drawing, call `render(...)` with typed data and optional image bytes.
- **Privacy** controls change the image only. Treat returned owner data, progress and images as private. Keep credentials outside version control.
- **Caching** is limited to downloaded artwork in `.starrail_cache/`. The SDK manages game data and metadata. Use `async with` or `await cards.close()` to release owned resources.

## Work on the project

```sh
python -m pip install -e ".[test,docs]"
python -m pytest -q
python -m build
python -m mkdocs build --strict
```

Tests run offline. The [example renderer](main.py) is a separate live command. Read the [gallery instructions](docs/examples/index.md) before running it with your own account.
