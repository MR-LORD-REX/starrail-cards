# Architecture

Starrail Cards keeps provider access, response models and Pillow drawing in
separate layers. A client call fetches one SDK response, sends it through the
rendering pipeline and returns a typed result containing the image and any
navigation metadata.

## Request flow

1. `clients/` adapts Enka and HoYoLAB credentials and calls the matching SDK.
2. `client.py` owns the async client lifetime and shared cache configuration.
3. `pipeline.py` validates options, prepares optional optimizer scoring, builds
   a layout and coordinates artwork loading.
4. `cards/` contains layout dispatch, Pillow drawing, typography and card
   specific helpers. Layout code receives typed SDK models rather than account
   credentials.
5. `assets_manager.py` resolves packaged artwork and downloaded public assets
   through `cache.py`.
6. `models/` defines options, typed results and navigation objects. The caller
   receives a `CardResult` (or a specialized profile, exploration or Currency
   Wars result) with an RGB Pillow image.

The flow can be reused without another provider request. Pass a retained SDK
response to [`render_from_data`](../guides/replay.md#replay-api) and select a
new option set. For a fully offline draw, use the lower-level `cards.render`
function with prepared data and artwork.

## Async boundaries

Network calls and SDK parsing remain asynchronous. Pillow layout and drawing
are synchronous work, so the pipeline runs them in worker threads and limits
the number of simultaneous renders per event loop. Cancellation drains a
worker before its render slot and image resources are released.

The optimizer client is optional and created lazily only when a benchmark is
requested. Closing a card client drains active calls, then closes resources it
owns. Borrowed SDK clients and caller-provided caches remain the caller's
responsibility.

## Data and privacy boundaries

The renderer never reads credentials. Provider clients produce SDK models, and
only the requested model and public artwork cross into the layout layer. A
result's `data` field is omitted unless `need_data=True`; when retained it is
the original SDK response and should be treated as private. Image privacy
options hide player labels in the rendered image but cannot remove identifying
data from a retained response. See the [privacy guide](../guides/privacy.md)
for the sharing checklist.

## Package boundaries

| Area | Responsibility |
| --- | --- |
| `clients/` | Provider requests and account authentication inputs |
| `pipeline.py` | Validation, scoring, artwork preparation and thread hand-off |
| `cards/` | Layout definitions and Pillow drawing |
| `assets_manager.py`, `cache.py` | Packaged and downloaded public artwork |
| `models/` | Public options, results and navigation types |
| `errors.py` | Stable exceptions exposed to callers |

Keeping these boundaries makes a layout testable with synthetic SDK fixtures,
keeps live account credentials out of drawing code and allows new provider
methods to reuse the same result and replay machinery.

