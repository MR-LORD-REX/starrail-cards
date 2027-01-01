# Render your first card

Use Python 3.11 or later. From the repository root, install the package in your active environment.

```sh
python -m pip install -e .
```

The package includes the fonts, layout assets and translations. It installs [hoyo-py](https://mr-lord-rex.github.io/hoyo-py/) and [hsr-opt](https://pypi.org/project/hsr-opt/) automatically. Scoring is opt-in.

## Start with a public showcase

Save the following as `showcase.py`. Run `python showcase.py` and enter a game UID with a visible showcase. Enka needs no account cookies. The first render may download artwork.

```python
import asyncio
from contextlib import closing

from starrail_cards import StarrailCards


async def main(uid: str) -> None:
    async with StarrailCards.EnkaCards(lang="en") as cards:
        result = await cards.profile_card(uid)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "showcase.png")
        if not result.profile_characters:
            return
        featured = result.profile_characters[0]
        build = await cards.character_card(
            uid, featured.id, template=2, show_name=False, show_uid=False
        )
        with closing(build.card) as image:
            await asyncio.to_thread(image.save, "portrait.png")


asyncio.run(main(input("Game UID: ").strip()))
```

This saves `showcase.png` and, if a build is available, `portrait.png`. The first file shows the player's public details. The second hides the nickname and UID. Use an exact ID from `profile_characters` because forms can have different IDs.

[![Portrait build with an equipment list and trace tree](../examples/enka-character-portrait.jpg)](../examples/enka-character-portrait.jpg){ .card-preview }

## Use the same API in your app

- In a bot, notebook or server with a running event loop, call `await main(uid)` directly. Keep a client open for repeated requests on that loop.
- Choose [HoYoLAB](accounts.md) for a full roster or battle history. If you already use `hoyo-py`, [borrow your SDK client](clients.md).
- Use [`render`](../guides/offline.md) with a typed response and prepared images when network access is unavailable.

## Preview the documentation

The documentation dependencies are optional. From the checkout, run

```sh
python -m pip install -e ".[docs]"
python -m mkdocs build --strict
python -m mkdocs serve
```

The local site uses the existing [gallery files](../examples/index.md). Building it does not contact the game providers or generate fresh cards.
