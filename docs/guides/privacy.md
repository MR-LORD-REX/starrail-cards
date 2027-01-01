# Privacy

Decide who may see the image, the navigation and the underlying data separately. A card can reveal account details even with `need_data=False`. Keep owner images, selection lists and snapshots available only to the authorized owner.

| View | Visible information | Controls |
| --- | --- | --- |
| [Character](artwork.md) | Nickname, game UID, equipment and stats | `show_name=False` and `show_uid=False` hide the two player labels independently. The character name remains. |
| [Profiles and overview](../clients/hoyolab/index.md#profiles) | Name, UID, roster or account totals. Enka can include a signature and birthday. | Treat these images as identifying. The character flags are specific to builds. |
| [Events and endgame calendars](../clients/hoyolab/index.md#calendars) | Schedule by default, owner progress with `personal=True` | Leave `personal=False` for the public view. |
| [Battle cards](../clients/hoyolab/index.md#battles) | UID, lineups, scores, times and sometimes an Anomaly role name | Review the complete header and records before sharing. |
| [Owner progress](../clients/hoyolab/index.md#owner-progress) | Activity, achievements or treasure counts | Limit delivery to the owner. |

## Keep account data separate

- Request `need_data=True` only when you need a replay or the original model. `result.data` is the exact SDK object. It can contain all worlds, roster entries, archived runs or progress even when the image shows a subset.
- Pydantic excludes `result.card` from dumps. The response, score and navigation can still appear. Avoid logging these objects, unfiltered provider errors or copied configuration.
- The [artwork cache](cache.md) contains public images. The SDK handles account response caching. Do not use this directory for private snapshots or finished cards.
- Live [scoring](scoring.md) sends build details to a separate optimizer service. The SDK removes player identity and UID. To avoid a scoring request, omit `benchmark` or reuse a compatible result.
- Keep [account credentials](../getting-started/accounts.md) outside version control. In a multi-user app, authorize every request and isolate retained snapshots by owner.

## How the examples are prepared

The [gallery generator](../examples/index.md#regenerate-the-gallery) draws character cards with both player labels hidden. It uses copies of profile and Anomaly role data with illustrative identifiers, removes the Enka signature, birthday and profile card number, and supplies a sample UID to the battle layouts. The account statistics, progress and equipment are real. They can still identify a player to someone familiar with the account. Review the generated pictures before distributing a site.
