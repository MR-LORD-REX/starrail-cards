# HoYoLAB

`HoyolabCards` and `StarrailCards.HoyolabCards` are the same class. Configure a [general account](../../getting-started/accounts.md) first. A public method takes a target UID and respects that player's record visibility. Owner methods require matching `private_cookies` on every call.

## Profiles

| Method | Access | Output |
| --- | --- | --- |
| [`info_card`](info_card.md) | Public | Account totals and challenge summaries |
| [`profile_card`](profile_card.md) | Owner | One page from the complete roster |
| [`character_card`](character_card.md) | Owner | One detailed build, optionally scored |

## Calendars

Use the configured role or provide another role with its matching credentials.

| Method | Output |
| --- | --- |
| [`banners_card`](banners_card.md) | Character and Light Cone warps |
| [`events_card`](events_card.md) | Event windows, rewards and optional progress |
| [`endgame_card`](endgame_card.md) | Challenge rotations and optional results |

## Battles

All five methods accept a public target UID. Aliases have the same signature and return type as the original method.

| Method | Alias | Selection |
| --- | --- | --- |
| [`moc_card`](moc_card.md) | `memory_of_chaos` | Current or previous period |
| [`pf_card`](pf_card.md) | `pure_fiction` | Current or previous period |
| [`shadow_card`](shadow_card.md) | `apocalyptic_shadow` | Current or previous period |
| [`anomaly_card`](anomaly_card.md) | — | First returned record |
| [`cw_card`](cw_card.md) | `currency_war` | Zero-based archive index |

## Owner progress

| Method | Output |
| --- | --- |
| [`notes_card`](notes_card.md) | Trailblaze Power, recovery and counters |
| [`achievements_card`](achievements_card.md) | Medals and progress by series |
| [`exploration_card`](exploration_card.md) | World overview or treasure counts by map |

## Construct a client

::: starrail_cards.clients.hoyolab.HoyolabCards.__init__

See [client reuse](../../getting-started/clients.md) and the [return type table](../../models/index.md).
