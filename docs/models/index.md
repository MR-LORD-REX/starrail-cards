# Model reference

Each card method returns a [result](results.md) with an RGB Pillow image in `.card`.
Use `need_data=True` to keep the exact [hoyo-py](https://pypi.org/project/hoyo-py/)
response in `.data`. Its type is the `T` in `CardResult[T]`.

For a second view of the same response, pass the matching [options](options.md)
to `await render_from_data(data, options=...)`. It can download missing artwork.
For offline drawing, `render(data, artwork, options=...)` returns a Pillow image
directly. Import all the card models and both render functions from `starrail_cards`.

## Enka

| Method | SDK type `T` | Options for replay | Result |
| --- | --- | --- | --- |
| [`profile_card`](../clients/enka/profile_card.md) | `EnkaProfile` | [CardOptions](options.md#cardoptions) | [ProfileCardResult](results.md#profilecardresult) |
| [`character_card`](../clients/enka/character_card.md) | `EnkaCharacter` | [CharacterOptions](options.md#characteroptions) | [CardResult](results.md#cardresult) |

## HoYoLAB

| Method | SDK type `T` | Options for replay | Result |
| --- | --- | --- | --- |
| [`profile_card`](../clients/hoyolab/profile_card.md) | `OwnedCharacters` | [ProfileOptions](options.md#profileoptions) | [ProfileCardResult](results.md#profilecardresult) |
| [`character_card`](../clients/hoyolab/character_card.md) | `OwnedCharacter` | [CharacterOptions](options.md#characteroptions) | [CardResult](results.md#cardresult) |
| [`info_card`](../clients/hoyolab/info_card.md) | `Info` | [CardOptions](options.md#cardoptions) | [CardResult](results.md#cardresult) |
| [`banners_card`](../clients/hoyolab/banners_card.md) | `Banners` | [BannerOptions](options.md#banneroptions) | [CardResult](results.md#cardresult) |
| [`events_card`](../clients/hoyolab/events_card.md) | `Events` | [ScheduleOptions](options.md#scheduleoptions) | [CardResult](results.md#cardresult) |
| [`endgame_card`](../clients/hoyolab/endgame_card.md) | `EndgameSchedules` | [ScheduleOptions](options.md#scheduleoptions) | [CardResult](results.md#cardresult) |
| [`moc_card`](../clients/hoyolab/moc_card.md) | `EndgameRecord` | [BattleOptions](options.md#battleoptions) | [CardResult](results.md#cardresult) |
| [`pf_card`](../clients/hoyolab/pf_card.md) | `EndgameRecord` | [BattleOptions](options.md#battleoptions) | [CardResult](results.md#cardresult) |
| [`shadow_card`](../clients/hoyolab/shadow_card.md) | `EndgameRecord` | [BattleOptions](options.md#battleoptions) | [CardResult](results.md#cardresult) |
| [`anomaly_card`](../clients/hoyolab/anomaly_card.md) | `AnomalyRecords` | [BattleOptions](options.md#battleoptions) | [CardResult](results.md#cardresult) |
| [`cw_card`](../clients/hoyolab/cw_card.md) | `CurrencyWars` | [BattleOptions](options.md#battleoptions) | [CurrencyWarsCardResult](results.md#currencywarscardresult) |
| [`notes_card`](../clients/hoyolab/notes_card.md) | `Notes` | [CardOptions](options.md#cardoptions) | [CardResult](results.md#cardresult) |
| [`achievements_card`](../clients/hoyolab/achievements_card.md) | `AchievementProgress` | [CardOptions](options.md#cardoptions) | [CardResult](results.md#cardresult) |
| [`exploration_card`](../clients/hoyolab/exploration_card.md) | `ExplorationProgress` | [ExplorationOptions](options.md#explorationoptions) | [ExplorationCardResult](results.md#explorationcardresult) |

## Choosing another view

[Navigation](navigation.md) works with the default `need_data=False`. Use
`next_start` to page through a roster, `next_index` to select a Currency Wars run,
or `world_ids` to offer exploration destinations. To keep all views tied to one
snapshot, retain the first response with `need_data=True` and reuse it for each
selection.

**Privacy matters even when `.data` is empty.** Owner results can still include
the entire roster's names and IDs, world names and images of private progress.
Keep those results scoped to the owner.
