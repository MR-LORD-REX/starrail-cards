"""Shared async flow for provider requests and reusing a response in memory."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Awaitable, Callable
from functools import partial
from typing import Any, TypeVar, cast, overload
from weakref import WeakValueDictionary

import hsr_opt
from hoyo.games.hsr.models.characters import (
    EnkaCharacter,
    OwnedCharacter,
    OwnedCharacters,
)
from hoyo.games.hsr.models.endgame import CurrencyWars
from hoyo.games.hsr.models.profile import EnkaProfile
from hoyo.games.hsr.models.progress import ExplorationProgress
from PIL import Image

from .assets_manager import AssetManager
from .cache import AssetCache
from .cards import CardData, RenderOptions
from .cards._dispatch import _draw, _layout
from .cards.profile.utils import page_for
from .errors import CardOptionError, ClientClosedError
from .models.options import (
    BattleOptions,
    CharacterOptions,
    ExplorationOptions,
    ProfileOptions,
)
from .models.results import (
    CardResult,
    CurrencyWarsCardResult,
    ExplorationCardResult,
    ProfileCardResult,
    ProfileCharacter,
    RosterNavigation,
    RunNavigation,
    World,
    WorldNavigation,
)
from .optimizer import _Optimizer

_T = TypeVar("_T", bound=CardData)
_Profile = TypeVar("_Profile", EnkaProfile, OwnedCharacters)
_Result = TypeVar("_Result", bound=CardResult[Any])
_WorkerResult = TypeVar("_WorkerResult")
# A drawing worker can hold several full-size oversampled images. Share the
# slots between clients on the same loop, including short-lived replay calls.
_limits: WeakValueDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = WeakValueDictionary()
_lock = threading.Lock()


def _render_slots() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    with _lock:
        slots = _limits.get(loop)
        if slots is None:
            slots = asyncio.Semaphore(2)
            _limits[loop] = slots
        return slots


async def _run_worker(job: Callable[[], _WorkerResult]) -> _WorkerResult:
    # A cancelled await cannot stop a thread. Drain it before releasing a
    # render slot or letting the caller close its artwork and reuse the data.
    worker = asyncio.create_task(asyncio.to_thread(job))
    try:
        return await asyncio.shield(worker)
    except asyncio.CancelledError:
        drain = asyncio.gather(worker, return_exceptions=True)
        while not drain.done():
            try:
                await asyncio.shield(drain)
            except asyncio.CancelledError:
                continue
        raise


def _validate_artwork(options: CharacterOptions) -> None:
    image = options.artwork
    if image is None:
        return
    try:
        # Pillow may defer decoding (including PNG metadata) until load().
        image.load()
        width, height = image.size
        if image.getexif().get(274) in (5, 6, 7, 8):
            width, height = height, width
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
        raise CardOptionError("The supplied artwork could not be read.") from None
    if options.center is not None:
        x, y = options.center
        if x > width or y > height:
            raise CardOptionError("center must lie inside the EXIF-oriented artwork.")


def _result_model(cls: type[_Result], data: CardData) -> type[_Result]:
    # Specialize the Pydantic model even when data is omitted. The public
    # response schema should still name the exact SDK type for this card.
    return cast(type[_Result], cls.__class_getitem__(type(data)))


def _result(
    data: _T, options: RenderOptions | None, image: Image.Image, need_data: bool
) -> CardResult[_T]:
    source = data if need_data else None
    if isinstance(data, (OwnedCharacters, EnkaProfile)):
        page_info = None
        if isinstance(data, OwnedCharacters):
            start = options.start if isinstance(options, ProfileOptions) else 1
            page = page_for(data, start)
            page_info = RosterNavigation(
                start=page.start, end=page.end, total=page.total,
                character_ids=[entry.id for entry in page.characters],
                previous_start=page.previous_start, next_start=page.next_start,
            )
        return _result_model(ProfileCardResult, data)(
            card=image, data=source, navigation=page_info,
            profile_characters=[
                ProfileCharacter(id=entry.id, name=entry.name) for entry in data.characters
            ],
        )
    if isinstance(data, ExplorationProgress):
        selected = options.world_id if isinstance(options, ExplorationOptions) else None
        worlds = [World(id=w.id, name=w.name) for w in data.worlds] if selected is None else []
        return _result_model(ExplorationCardResult, data)(
            card=image, data=source, worlds=worlds,
            navigation=WorldNavigation(world_id=selected, world_ids=[w.id for w in data.worlds]),
        )

    if isinstance(data, CurrencyWars) and isinstance(options, BattleOptions):
        index, count = options.run_index, len(data.archives)
        run = RunNavigation(
            run_index=index, count=count,
            previous_index=index - 1 if index > 0 else None,
            next_index=index + 1 if index + 1 < count else None,
        )
        return _result_model(CurrencyWarsCardResult, data)(card=image, data=source, navigation=run)
    score = options.benchmark_result if need_data and isinstance(options, CharacterOptions) else None
    return _result_model(CardResult, data)(card=image, data=source, benchmark=score)


class _Pipeline:
    def __init__(self, cache: AssetCache | None, optimizer: hsr_opt.Client | None) -> None:
        self.assets = AssetManager(cache)
        self.optimizer = _Optimizer(optimizer)
        self._active = 0
        self._idle = asyncio.Event()
        self._idle.set()
        self._closing: asyncio.Task[None] | None = None

    def _check_open(self) -> None:
        if self._closing is not None:
            raise ClientClosedError("The card client is closed.")

    async def _request(
        self,
        source: Callable[[], Awaitable[_T]] | _T,
        options: RenderOptions | None,
        need_data: bool,
    ) -> CardResult[_T]:
        self._check_open()
        if type(need_data) is not bool:
            raise CardOptionError("need_data must be a boolean.")
        self._active += 1
        self._idle.clear()
        try:
            if isinstance(options, CharacterOptions) and options.artwork is not None:
                async with _render_slots():
                    await _run_worker(partial(_validate_artwork, options))
            data = await source() if callable(source) else source
            cone = None
            revision = None
            if isinstance(data, (EnkaCharacter, OwnedCharacter)) and isinstance(options, CharacterOptions):
                options, cone = await self.optimizer.prepare(data, options)
                if options.benchmark_result is not None:
                    revision = options.benchmark_result.engineRevision

            layout = _layout(data, options, cone)
            try:
                groups = await _run_worker(layout.groups)
            except CardOptionError:
                raise
            except ValueError as exc:
                raise CardOptionError(str(exc)) from exc
            images = await self.assets.prepare(groups, revision=revision)

            def draw() -> CardResult[_T]:
                return _result(data, options, _draw(layout, data, images), need_data)

            async with _render_slots():
                return await _run_worker(draw)
        finally:
            self._active -= 1
            if self._active == 0:
                self._idle.set()

    async def _close_resources(self) -> None:
        await self._idle.wait()
        try:
            await self.assets.close()
        finally:
            await self.optimizer.close()

    async def close(self) -> None:
        """Drain active calls and release owned resources.

        Repeated calls are safe. Borrowed clients and the image cache remain
        available to their owners.
        """
        if self._closing is None:
            self._closing = asyncio.create_task(self._close_resources())
        await asyncio.shield(self._closing)


@overload
async def render_from_data(
    data: _Profile, *, options: RenderOptions | None = None, need_data: bool = False,
    cache: AssetCache | None = None, optimizer: hsr_opt.Client | None = None,
) -> ProfileCardResult[_Profile]: ...


@overload
async def render_from_data(
    data: ExplorationProgress, *, options: RenderOptions | None = None, need_data: bool = False,
    cache: AssetCache | None = None, optimizer: hsr_opt.Client | None = None,
) -> ExplorationCardResult[ExplorationProgress]: ...


@overload
async def render_from_data(
    data: CurrencyWars, *, options: RenderOptions | None = None, need_data: bool = False,
    cache: AssetCache | None = None, optimizer: hsr_opt.Client | None = None,
) -> CurrencyWarsCardResult[CurrencyWars]: ...


@overload
async def render_from_data(
    data: _T, *, options: RenderOptions | None = None, need_data: bool = False,
    cache: AssetCache | None = None, optimizer: hsr_opt.Client | None = None,
) -> CardResult[_T]: ...


async def render_from_data(
    data: _T, *, options: RenderOptions | None = None, need_data: bool = False,
    cache: AssetCache | None = None, optimizer: hsr_opt.Client | None = None,
) -> CardResult[_T]:
    """Render another view without fetching account data again.

    Args:
        data: Existing SDK response, for example a previous result's data.
        options: Matching layout options such as ProfileOptions(start=9).
            Supply BattleOptions(uid=...) for a battle record.
        need_data: Include the original SDK response and any benchmark if True.
        cache: Optional shared image cache. Missing public artwork can be downloaded.
        optimizer: Optional borrowed optimizer for a requested character score.

    Returns:
        A card with navigation and optional source data. For a fully offline
        Pillow image, use starrail_cards.cards.render with prepared artwork.

    Raises:
        CardOptionError: The response or selection is incompatible.
        OptimizerError: A requested live benchmark failed.
        RenderError: The selected layout could not draw the data.
    """
    if not isinstance(data, CardData):
        raise CardOptionError("render_from_data requires a supported SDK response.")
    pipeline = _Pipeline(cache, optimizer)
    try:
        return await pipeline._request(data, options, need_data)
    finally:
        await pipeline.close()
