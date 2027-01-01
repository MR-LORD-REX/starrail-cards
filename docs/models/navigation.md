# Navigation and selections

Navigation works with `need_data=False`. Pass the returned position or ID to
the next client call. To draw from the same response without fetching another
account record, set `need_data=True` on the first call and reuse `result.data`
with `render_from_data`.

| View | Selection to pass | Starting value |
| --- | --- | --- |
| [Owner roster](#rosternavigation) | `start` | `1` for the first build |
| [Currency Wars](#runnavigation) | `run_index` | `0` for the first run |
| [Exploration](#worldnavigation) | `world_id` | `None` for the overview |

The library supplies every field in the tables below. Fields that allow
`None` still appear when their value is unavailable. The examples use
illustrative IDs, so take actual selections from the response.

## ProfileCharacter

::: starrail_cards.models.results.ProfileCharacter
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

[Enka](../clients/enka/profile_card.md) and
[HoYoLAB](../clients/hoyolab/profile_card.md) both populate
[`profile_characters`](results.md#profilecardresult) in provider order.

| Field | Type | Example | Meaning |
| --- | --- | --- | --- |
| `id` | `int` | `1001` | Pass this exact character or form ID to `character_card` on the provider that supplied the profile, either [Enka](../clients/enka/character_card.md) or [HoYoLAB](../clients/hoyolab/character_card.md). |
| `name` | `str` or `None` | `"March 7th"` | Localized name. If metadata is missing, use `str(character.id)` as a display label. |

## RosterNavigation

::: starrail_cards.models.results.RosterNavigation
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

A [HoYoLAB profile](../clients/hoyolab/profile_card.md) shows up to eight
builds per image. For 18 builds, the page starts are `1`, `9` and `17`.
The example values describe the last page.

| Field | Type | Example | Meaning |
| --- | --- | --- | --- |
| `start` | `int` | `17` | One-based position of the first visible build. |
| `end` | `int` | `18` | Inclusive one-based position of the last visible build. An empty roster has `start=1` and `end=0`. |
| `total` | `int` | `18` | Number of builds in the entire roster. |
| `character_ids` | `list[int]` | `[1001, 1002]` | IDs on this image in drawing order. [`profile_characters`](results.md#profilecardresult) includes every page. |
| `previous_start` | `int` or `None` | `9` | Start of the previous page. The first page has `None`. |
| `next_start` | `int` or `None` | `None` | Start of the next page. The last page has `None`. |

This helper uses [ProfileOptions](options.md#profileoptions) to render the
next page from a retained owner roster. It returns `None` at the last page.

```python
from hoyo.games.hsr.models.characters import OwnedCharacters

from starrail_cards import ProfileCardResult, ProfileOptions, render_from_data


async def next_page(
    current: ProfileCardResult[OwnedCharacters],
) -> ProfileCardResult[OwnedCharacters] | None:
    page = current.navigation
    if page is None or page.next_start is None:
        return None
    if current.data is None:
        raise ValueError("Request the initial roster with need_data=True.")
    return await render_from_data(
        current.data,
        options=ProfileOptions(start=page.next_start),
        need_data=True,
    )
```

## RunNavigation

::: starrail_cards.models.results.RunNavigation
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

[Currency Wars](../clients/hoyolab/cw_card.md) returns
[`navigation`](results.md#currencywarscardresult) even for an empty archive.
Use the same UID when replaying a run with [BattleOptions](options.md#battleoptions).

| Field | Type | Example | Meaning |
| --- | --- | --- | --- |
| `run_index` | `int` | `1` | Zero-based position in the SDK archive. Only `0` is valid for an empty archive. |
| `count` | `int` | `3` | Number of available runs. A count of `0` means the card shows the empty state. |
| `previous_index` | `int` or `None` | `0` | Index of the previous run. The first run has `None`. |
| `next_index` | `int` or `None` | `2` | Index of the next run. The last run has `None`. |

Check `previous_index is not None` before enabling a previous button. The
value `0` selects a valid first run.

## World

::: starrail_cards.models.results.World
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

The [exploration overview](../clients/hoyolab/exploration_card.md) provides
[`worlds`](results.md#explorationcardresult) for a list of destinations.

| Field | Type | Example | Meaning |
| --- | --- | --- | --- |
| `id` | `int` | `601` | SDK world ID accepted by [ExplorationOptions](options.md#explorationoptions). |
| `name` | `str` | `"First world"` | Localized name to display in the list. |

## WorldNavigation

::: starrail_cards.models.results.WorldNavigation
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

Both the [exploration overview and world detail](../clients/hoyolab/exploration_card.md)
include the available IDs. Keep the overview's [world list](#world) if you
want to display localized destination names while viewing a single world.

| Field | Type | Example | Meaning |
| --- | --- | --- | --- |
| `world_id` | `int` or `None` | `601` | Selected world ID. Pass `None` to return to the overview. |
| `world_ids` | `list[int]` | `[601, 501]` | All available IDs in SDK order. Choose an ID from this list. An unknown ID raises `CardOptionError`. |
