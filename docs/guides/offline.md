# Offline rendering

`render(data, artwork, options=...)` accepts a validated `hoyo-py` response and returns a watermarked RGB Pillow image. It works without a client, credentials, an image cache or a network connection. In async applications, move the whole draw to a worker with `asyncio.to_thread`.

## Run a complete example

This small synthetic owner snapshot can be drawn without an account. Medal totals and series counts are supplied separately.

```python
from contextlib import closing

from hoyo.games.hsr.models.progress import AchievementProgress

from starrail_cards import render

snapshot = AchievementProgress.model_validate(
    {
        "meta": {"provider": "hoyolab", "language": "en"},
        "gold": 1,
        "silver": 2,
        "bronze": 4,
        "categories": [
            {"id": 10, "name": "The Journey", "current": 7, "total": 12, "icon": ""}
        ],
    }
)
with closing(render(snapshot)) as image:
    image.save("offline.png")
```

[Match the SDK response to its options](../models/index.md). Supply `BattleOptions(uid=...)` for all five battle methods. A scored character needs `CharacterOptions(benchmark=True, benchmark_result=...)` with a matching [saved score](scoring.md).

## Provide artwork

Optional artwork is a mapping from each exact source URL to **encoded image bytes**, such as PNG or WebP bytes. Preserve query arguments and use the URL from the model. If an optional image is absent or undecodable, the template uses its fallback. Standard layout assets, icons and fonts come from the installed package.

```python
from contextlib import closing
from pathlib import Path

from hoyo.games.hsr.models.progress import AchievementProgress

from starrail_cards import render


def save_series(data: AchievementProgress, icon_path: Path) -> None:
    url = data.categories[0].icon if data.categories else None
    artwork = {url: icon_path.read_bytes()} if url else {}
    with closing(render(data, artwork)) as image:
        image.save("series.png")
```

Use `CharacterOptions(artwork=...)` for a custom Pillow image. See [artwork positioning](artwork.md).

## Preserve missing values on replay

Use the response model's round-trip serialization and exclude fields that were never set. A missing event progress field must remain distinguishable from a reported zero. Restore the original type before rendering.

```python
from hoyo.games.hsr.models.calendar import Events


def copy_events(data: Events) -> Events:
    payload = data.model_dump_json(round_trip=True, exclude_unset=True)
    return Events.model_validate_json(payload)
```

The library does not persist these snapshots. Keep any copies you create within the owner's authorization and retention limits. Use [async replay](replay.md) when the library should prepare missing public artwork and return navigation.

## Render API

::: starrail_cards.cards._dispatch.render
