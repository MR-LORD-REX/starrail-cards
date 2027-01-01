# Starrail Cards

Turn a Honkai: Star Rail showcase or HoYoLAB record into an RGB [Pillow](https://pillow.readthedocs.io/en/stable/reference/Image.html) image. The two async clients cover 16 card methods and 13 languages. A single character build can produce four views with different orientations and scoring settings.

[![Landscape character build with Light Cone, traces, stats and relics](examples/enka-character.jpg)](clients/enka/character_card.md){ .card-preview .landscape }

[Render your first card](getting-started/index.md){ .md-button .md-button--primary }
[View the gallery](examples/index.md){ .md-button }

## Choose a starting point

| You have | Start here |
| --- | --- |
| A public game UID | [Enka showcase](clients/enka/profile_card.md) and [featured builds](clients/enka/character_card.md) |
| A configured HoYoLAB account | [Overview, calendars and battle records](clients/hoyolab/index.md) |
| The matching owner's credentials | [Full roster](clients/hoyolab/profile_card.md), [notes](clients/hoyolab/notes_card.md), [achievements](clients/hoyolab/achievements_card.md) and [exploration](clients/hoyolab/exploration_card.md) |
| An existing SDK response | [Replay a selection](guides/replay.md) or [draw entirely offline](guides/offline.md) |

## What a call returns

`result.card` is the image. You can use it after the client closes. Save it or pass it to your application, then close the image. Profiles, exploration and Currency Wars also return [navigation](models/navigation.md), even when you omit account data.

Set `need_data=True` to reuse the original SDK response. [Privacy controls](guides/privacy.md) apply to the picture only. With [scoring](guides/scoring.md) enabled, a live benchmark sends build data to the optimizer service.

[All methods and return types](models/index.md) · [Template sizes](guides/artwork.md) · [Error handling](guides/lifecycle.md)
