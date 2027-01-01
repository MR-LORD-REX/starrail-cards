# Enka character

Draw one build from the public showcase. The script looks up the first available form ID using [`profile_card`](profile_card.md). You can pass a known ID directly. An absent or hidden build can raise `CharacterNotFoundError`.

Use `template=2` for portrait and `benchmark=True` to request a [score](../../guides/scoring.md). Either orientation supports [custom artwork](../../guides/artwork.md). The examples below hide the player's nickname and UID.

## Example

**Public Enka showcase.** Enter a game UID with visible featured characters. No cookies are required.

```python
import asyncio
from contextlib import closing

from starrail_cards import EnkaCards


async def main(uid: str) -> None:
    async with EnkaCards() as cards:
        profile = await cards.profile_card(uid)
        profile.card.close()
        if not profile.profile_characters:
            return
        character_id = profile.profile_characters[0].id
        result = await cards.character_card(
            uid, character_id,
            show_name=False, show_uid=False,
        )
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "enka-character.png")


asyncio.run(main(input("Game UID: ").strip()))
```

## Output

The method returns [`CardResult[EnkaCharacter]`](../../models/results.md#cardresult). Set `need_data=True` to retain the original [`EnkaCharacter`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/models/characters/#hoyo.games.hsr.models.characters.EnkaCharacter) from [`fetch_character`](https://mr-lord-rex.github.io/hoyo-py/games/hsr/api/enka/). For a second view, use [`CharacterOptions`](../../models/options.md#characteroptions) with `render_from_data`.

### Landscape

[![Landscape build with Light Cone, trace tree, stats and relics](../../examples/enka-character.jpg)](../../examples/enka-character.jpg){ .card-preview .landscape }

### Portrait

[![Portrait layout with stats and relics](../../examples/enka-character-portrait.jpg){ loading=lazy }](../../examples/enka-character-portrait.jpg){ .card-preview }

### Landscape with benchmark

[![Landscape optimizer score, team and damage distribution](../../examples/enka-character-benchmark.jpg){ loading=lazy }](../../examples/enka-character-benchmark.jpg){ .card-preview .landscape }

### Portrait with benchmark

[![Portrait optimizer panel with team and equipment ratings](../../examples/enka-character-portrait-benchmark.jpg){ loading=lazy }](../../examples/enka-character-portrait-benchmark.jpg){ .card-preview }

## Method reference

::: starrail_cards.clients.enka.EnkaCards.character_card

The library preserves SDK errors. See [errors and cleanup](../../guides/lifecycle.md) for configuration, access and rendering failures.
