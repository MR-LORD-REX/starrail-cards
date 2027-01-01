# Errors and cleanup

Prefer `async with` for a short-lived client. For a bot or web service, create one client per provider per event loop and reuse it until shutdown. `await cards.close()` waits for active requests, releases owned sessions and can be called repeatedly. A borrowed SDK or optimizer remains the caller's responsibility.

## Handle the error you can recover from

| Error | Meaning | Suggested action |
| --- | --- | --- |
| `hoyo.core.errors.HoyoError` | SDK configuration, authentication, record visibility, missing build or network error | Inspect the specific SDK exception type. Check credentials, game UID, selected form and data visibility. |
| `hsr_opt.OptimizerError` | A requested score failed | Offer an unscored render if appropriate. |
| `pydantic.ValidationError` | An option model was constructed with invalid input | Correct the invalid field before replay. |
| `CardOptionError` | Incompatible card settings, template, crop, selection or score | Choose a supported value or a returned ID. |
| `AssetError` | A required asset cannot be used | Verify the installed package data. Optional public images have visual fallbacks. |
| `RenderError` | The layout could not draw the response | Check the SDK model and the card options. |
| `ClientClosedError` | A request arrived during or after shutdown | Stop accepting work before closing the client. |

`CardError` is the base class for library-specific errors. SDK exceptions retain their own types. See [SDK errors](https://mr-lord-rex.github.io/hoyo-py/guides/errors/) and the per-method reference for details.

## Close images and clients separately

`contextlib.closing` calls `image.close()` after saving, including on error. This releases the pixel buffer of a generated Pillow image. Closing a card client leaves returned images available to the caller.

```python
import asyncio
from contextlib import closing

from hoyo.core.errors import HoyoError

from starrail_cards import CardError, EnkaCards


async def save_public_profile(uid: str) -> bool:
    cards = EnkaCards()
    try:
        result = await cards.profile_card(uid)
        with closing(result.card) as image:
            await asyncio.to_thread(image.save, "profile.png")
        return True
    except (HoyoError, CardError):
        return False
    finally:
        await cards.close()


asyncio.run(save_public_profile(input("Game UID: ").strip()))
```

This example turns a provider or card failure into `False`. A local save error such as `OSError` propagates. Avoid logging raw SDK payloads or credentials. Preserve cancellation by letting `asyncio.CancelledError` propagate through cleanup.

## Concurrent work

The async clients move drawing to worker threads and limit simultaneous draws on each event loop. If a draw is cancelled, the library lets the running worker finish before releasing its slot. A cancelled download waiter leaves other users of the same image free to continue.

Keep supplied artwork and SDK snapshots unchanged until each call finishes. For startup and shutdown with a borrowed client, see [client ownership](../getting-started/clients.md#who-closes-each-resource).
