# Templates and artwork

Choose a template for one [Enka](../clients/enka/character_card.md) or [HoYoLAB](../clients/hoyolab/character_card.md) character. Both providers return the same canvas sizes. Other card methods accept only `template=1` and adapt their height to the data.

| Character template | Standard | [Scored](scoring.md) |
| --- | --- | --- |
| `1` · Landscape | [1920 × 800](../examples/enka-character.jpg) | [2020 × 800](../examples/enka-character-benchmark.jpg) |
| `2` · Portrait | [1080 × 1280](../examples/enka-character-portrait.jpg) | [1080 × 1400](../examples/enka-character-portrait-benchmark.jpg) |

Choose portrait for narrow chat windows. Landscape shows the character, equipment, stats and relics side by side. Both orientations default to an unscored build with traces.

## Place the subject in a custom image

Pass a Pillow image as `artwork`. The library skips the default splash download, draws on a copy and leaves the source with you. Keep the source open until the request finishes. Its pixels stay out of the public artwork cache.

This helper works inside an existing Enka client. The point `(400, 240)` is measured in pixels from the upper-left corner **after** EXIF rotation. Choose a point inside your oriented image. For an automatic crop, omit `center` to use the center of the visible area.

```python
import asyncio
from contextlib import closing
from pathlib import Path

from PIL import Image

from starrail_cards import EnkaCards


async def custom_portrait(
    cards: EnkaCards, uid: str, character_id: int, source: Path
) -> None:
    with await asyncio.to_thread(Image.open, source) as artwork:
        result = await cards.character_card(
            uid, character_id,
            template=2, artwork=artwork, center=(400.0, 240.0),
            show_uid=False, show_name=False,
        )
    with closing(result.card) as image:
        await asyncio.to_thread(image.save, "custom.png")
```

## Reuse a crop at different resolutions

[`Focus`](../models/options.md#focus) uses fractions of the oriented width and height. For example, `x=0.4` and `y=0.3` mark a point 40% from the left and 30% from the top. A larger `zoom` enlarges the subject. The same proportions work on a resized copy of the artwork.

```python
from starrail_cards import CharacterOptions, Focus

options = CharacterOptions(
    template=2,
    focus=Focus(x=0.4, y=0.3, zoom=0.9),
    show_uid=False,
    show_name=False,
)
```

Pass this model to [`render_from_data`](replay.md), or pass `focus=options.focus` to a live character method. Normalized focus works on standard splashes too. Set either `center` or `focus`. A pixel center requires custom artwork.

## Control identity independently

`show_name` changes the player nickname. `show_uid` changes the game UID. Both default to `True`, and the character's name stays visible. See [privacy](privacy.md) for the limits of these flags.
