# Card results

Card methods and `await render_from_data(...)` each return one result. The
[method table](index.md) identifies the result class and SDK response type for
each card. All results share the fields below. The specialized classes add
selection details and give `navigation` a more specific type.

## CardResult

::: starrail_cards.models.results.CardResult
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

In `CardResult[T]`, `T` is the SDK model for the requested card. For example,
an [Enka character](../clients/enka/character_card.md) uses `EnkaCharacter`,
while a [HoYoLAB character](../clients/hoyolab/character_card.md) uses
`OwnedCharacter`.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `card` | `PIL.Image.Image` | Required | One loaded, watermarked RGB image. Use `result.card.size` for the width and height in pixels. Pydantic excludes it from model dumps. |
| `data` | `T` or `None` | `None` | With `need_data=True`, the exact response used for drawing. For a character, `result.data.character` is the original build even when scoring used overrides. |
| `navigation` | [RosterNavigation](navigation.md#rosternavigation), [RunNavigation](navigation.md#runnavigation), [WorldNavigation](navigation.md#worldnavigation) or `None` | `None` | Page, run or world selection when the card supports navigation. A character card returns `None`. |
| `benchmark` | `hsr_opt.BenchmarkResponse` or `None` | `None` | The score used for a character when both `benchmark=True` and `need_data=True`. Reuse it as [`benchmark_result`](options.md#characteroptions) for another orientation. |

You own the image, even after the client closes. This helper saves the image
without blocking the event loop and closes it when the write finishes.

```python
import asyncio
from contextlib import closing
from typing import Any

from starrail_cards import CardResult


async def save_card(result: CardResult[Any], path: str) -> None:
    def write_image() -> None:
        with closing(result.card) as image:
            image.save(path)

    await asyncio.to_thread(write_image)
```

**Keep owner data private.** `model_dump()` and `model_dump_json()` can include
the full SDK response and score. Hiding a nickname, UID or personal progress on
the image leaves the underlying response unchanged. The profile, archive and
exploration results below always have `benchmark=None`.

## ProfileCardResult

::: starrail_cards.models.results.ProfileCardResult
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

[Enka profiles](../clients/enka/profile_card.md) return
`ProfileCardResult[EnkaProfile]`. [HoYoLAB profiles](../clients/hoyolab/profile_card.md)
return `ProfileCardResult[OwnedCharacters]`. With `need_data=True`, `data` contains
the full showcase or owner roster, including builds outside the visible page.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `profile_characters` | List of [ProfileCharacter](navigation.md#profilecharacter) | Required | All character and form IDs and localized names in SDK order, even with `need_data=False`. Use `result.profile_characters[0].id` when the list has entries. |
| `navigation` | [RosterNavigation](navigation.md#rosternavigation) or `None` | `None` | HoYoLAB provides page positions and visible IDs in `navigation.character_ids`. Enka returns `None`. |

For an owner with 18 builds, the first image shows up to eight builds while
`len(result.profile_characters)` is `18`. Treat the full list as private.

## CurrencyWarsCardResult

::: starrail_cards.models.results.CurrencyWarsCardResult
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

[`cw_card`](../clients/hoyolab/cw_card.md) and its `currency_war` alias return
`CurrencyWarsCardResult[CurrencyWars]`. With `need_data=True`, `data.archives`
contains the entire archive in SDK order.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `navigation` | [RunNavigation](navigation.md#runnavigation) | Required | Use `result.navigation.count` to distinguish the first run from an empty archive. Both have `run_index=0`. |

## ExplorationCardResult

::: starrail_cards.models.results.ExplorationCardResult
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

[`exploration_card`](../clients/hoyolab/exploration_card.md) returns
`ExplorationCardResult[ExplorationProgress]`. With `need_data=True`, `data`
contains the complete private response on both the overview and detail views.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `navigation` | [WorldNavigation](navigation.md#worldnavigation) | Required | Check `result.navigation.world_id is None` for the overview. Both views include `navigation.world_ids`. |
| `worlds` | List of [World](navigation.md#world) | Required | The overview includes every world's ID and localized name in SDK order. A world detail returns `[]`. |
