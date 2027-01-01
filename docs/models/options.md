# Render options

Pass these models as `options=` to `render` or `render_from_data`.
On a client method, pass the individual settings as keywords, for example
`await cards.character_card(uid, character_id, template=2)` on Enka.

Option models are frozen Pydantic models. Creating one with invalid values or
unknown fields raises `pydantic.ValidationError`. A card method reports invalid
layout arguments or an unavailable selection with `CardOptionError`.

## CharacterOptions

::: starrail_cards.models.options.CharacterOptions
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

Both [Enka](../clients/enka/character_card.md) and
[HoYoLAB](../clients/hoyolab/character_card.md) support both orientations. The
privacy switches affect the image only. The character name remains visible.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `template` | `int` | `1` | Use `1` for landscape or `2` for portrait. |
| `artwork` | `PIL.Image.Image` or `None` | `None` | Supply an open Pillow image to replace the standard splash. The library leaves the original with you and excludes it from caching and model dumps. |
| `center` | `tuple[float, float]` or `None` | `None` | Choose a point in the custom artwork, such as `(600.0, 320.0)` pixels from the top left after EXIF rotation. The default centers on the visible artwork. |
| `focus` | [Focus](#focus) or `None` | `None` | Use a fractional position and zoom for custom or standard art. Choose either `focus` or `center`. |
| `show_uid` | `bool` | `True` | Set `False` to hide the game UID. |
| `show_name` | `bool` | `True` | Set `False` to hide the player nickname. |
| `benchmark` | `bool` | `False` | Set `True` to replace the trace panel with the score and team. |
| `benchmark_options` | [BenchmarkOptions](#benchmarkoptions) or `None` | `None` | Override the live scoring settings, for example `BenchmarkOptions(scoring_mode="dps")`. Requires `benchmark=True`. |
| `benchmark_result` | `hsr_opt.BenchmarkResponse` or `None` | `None` | Reuse a [saved score](results.md#cardresult) from the same character and provider. Requires `benchmark=True` and excludes `benchmark_options`. |

| Layout | Standard size in pixels | With benchmark in pixels |
| --- | --- | --- |
| Landscape | 1920 × 800 | 2020 × 800 |
| Portrait | 1080 × 1280 | 1080 × 1400 |

## Focus

::: starrail_cards.models.options.Focus
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

Pass a `Focus` instance to [CharacterOptions](#characteroptions) or either
provider's `character_card`. The defaults below apply when you construct
`Focus()`. Omitting `focus` lets the layout choose a crop for the artwork.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `x` | `float` | `0.5` | Fraction of the oriented width from the left, from `0` to `1` inclusive. A value of `0.4` places the subject 40% across the source. |
| `y` | `float` | `0.345` | Fraction of the oriented height from the top, from `0` to `1` inclusive. Use `0.25` for the upper quarter. |
| `zoom` | `float` | `0.78` | Positive magnification. A larger value such as `1.1` gives a tighter crop. |

```python
from starrail_cards import CharacterOptions, Focus

portrait = CharacterOptions(
    template=2,
    focus=Focus(x=0.4, y=0.25, zoom=1.1),
    show_uid=False,
)
```

## BenchmarkOptions

::: starrail_cards.models.options.BenchmarkOptions
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

With `benchmark=True` and no saved score, an async character render sends the
build to [hsr-opt](https://pypi.org/project/hsr-opt/). The SDK removes player
identity and UID. The synchronous `render` function requires a matching
`benchmark_result` for a scored card.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `team` | Tuple of three `hsr_opt.ConfiguredTeammate` objects or `None` | `None` | Supply three teammates in order, such as `(first, second, third)`. The optimizer chooses a team when omitted. |
| `custom_main` | `hsr_opt.CustomMain` or `None` | `None` | Override the main character's Eidolon, Light Cone and superimposition. The [original build](results.md#cardresult) stays unchanged. |
| `scoring_mode` | `hsr_opt.models.ScoringMode` | `"auto"` | Choose `"auto"`, `"dps"`, `"buffer"`, `"heal"` or `"shield"` for a supported kit. |
| `engine_character_id` | `int`, `str` or `None` | `None` | Select a supported kit for the same character. A string preserves a variant suffix, as in `"1003b1"` for character `1003`. |

```python
from hsr_opt import CustomMain
from starrail_cards import BenchmarkOptions, CharacterOptions

overrides = BenchmarkOptions(
    scoring_mode="dps",
    custom_main=CustomMain(eidolon=1, lightcone="23000", superimposition=1),
)
scored = CharacterOptions(benchmark=True, benchmark_options=overrides)
```

## CardOptions

::: starrail_cards.models.options.CardOptions
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

Use this model for the [Enka showcase](../clients/enka/profile_card.md),
[account overview](../clients/hoyolab/info_card.md),
[notes](../clients/hoyolab/notes_card.md) and
[achievements](../clients/hoyolab/achievements_card.md). The options below
inherit its `template` field.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `template` | `int` | `1` | All non-character cards currently accept only `1`, as in `CardOptions(template=1)`. |

## ProfileOptions

::: starrail_cards.models.options.ProfileOptions
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

Use [HoYoLAB profile](../clients/hoyolab/profile_card.md) results to obtain
the [next available start](navigation.md#rosternavigation).

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `start` | `int` | `1` | One-based position of the first visible build. `ProfileOptions(start=9)` selects builds 9 through 16 when available. An empty roster accepts only `1`. |

## BannerOptions

::: starrail_cards.models.options.BannerOptions
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

The [banner schedule](../clients/hoyolab/banners_card.md) uses the SDK's
`server_time` unless you override it.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `now` | Timezone-aware `datetime.datetime` or `None` | `None` | Fix the instant used to determine banner status and countdowns, for example `datetime(2026, 5, 1, tzinfo=UTC)` with `from datetime import UTC, datetime`. |

## ScheduleOptions

::: starrail_cards.models.options.ScheduleOptions
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

[Events](../clients/hoyolab/events_card.md) and
[endgame rotations](../clients/hoyolab/endgame_card.md) use the progress
already present in the response.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `personal` | `bool` | `False` | `ScheduleOptions(personal=True)` shows available account progress. The flag changes the image only. Any private progress remains in `.data` when requested. |

## BattleOptions

::: starrail_cards.models.options.BattleOptions
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

When replaying [Memory of Chaos](../clients/hoyolab/moc_card.md),
[Pure Fiction](../clients/hoyolab/pf_card.md),
[Apocalyptic Shadow](../clients/hoyolab/shadow_card.md),
[Anomaly Arbitration](../clients/hoyolab/anomaly_card.md) or
[Currency Wars](../clients/hoyolab/cw_card.md), pass the original target UID.
Live methods take the UID directly.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `uid` | `int` or `str` | Required | Game UID to print on the record, such as `"800000001"`. Some SDK records omit this value. |
| `run_index` | `int` | `0` | Zero-based [Currency Wars run](navigation.md#runnavigation). Use `1` for the second run. Keep `0` for other modes and for an empty archive. |

## ExplorationOptions

::: starrail_cards.models.options.ExplorationOptions
    options:
      members: false
      show_root_heading: false
      show_root_toc_entry: false
      show_docstring_attributes: false
      show_bases: false
      show_source: false

The [exploration card](../clients/hoyolab/exploration_card.md) returns
[available world IDs](navigation.md#worldnavigation) on both the overview and
detail views.

| Field | Type | Default | Meaning and example |
| --- | --- | --- | --- |
| `world_id` | `int` or `None` | `None` | Omit for the overview. Pass a returned ID, such as `overview.worlds[0].id` when the list has entries, to show that world's maps. |
