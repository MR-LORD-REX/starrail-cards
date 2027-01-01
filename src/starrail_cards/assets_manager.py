"""Read-only package resources and in-memory artwork for a single render."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
from functools import lru_cache
from importlib.resources import files
from importlib.resources.abc import Traversable
from io import BytesIO
from pathlib import Path
from typing import TypeAlias, TypeVar

from PIL import Image

from .cache import AssetCache, Download
from .errors import AssetError, ClientClosedError
from .http import ArtworkHTTP, _allowed

ASSETS = files("starrail_cards") / "assets"
ArtSource: TypeAlias = Traversable | bytes
Artwork: TypeAlias = Mapping[str, bytes]
_T = TypeVar("_T")


@lru_cache(maxsize=128)
def _file_bytes(source: Path) -> bytes:
    return source.read_bytes()


def _resource_bytes(source: Traversable) -> bytes:
    try:
        return _file_bytes(source) if isinstance(source, Path) else source.read_bytes()
    except OSError:
        raise AssetError(f"Cannot read packaged asset {source.name!r}.") from None


def open_image(source: ArtSource | None) -> Image.Image | None:
    """Decode one optional sprite without sharing mutable image objects.

    Args:
        source: A bundled resource or the encoded bytes of a downloaded image.

    Returns:
        An independent RGBA image, or None if the optional art is unavailable.
    """
    if source is None:
        return None
    try:
        content = source if isinstance(source, bytes) else _resource_bytes(source)
        with Image.open(BytesIO(content)) as image:
            return image.convert("RGBA")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, AssetError):
        return None


class AssetManager:
    """Resolve ordered sprite alternatives through a shared image cache.

    Attributes:
        cache: The image cache, which may be shared with other clients.
    """

    def __init__(
        self, cache: AssetCache | None = None, *, http: ArtworkHTTP | None = None
    ) -> None:
        """Create a manager for a single event loop.

        Args:
            cache: Borrowed image cache, defaulting to a new lazily created disk cache.
            http: Optional borrowed transport. An owned transport opens only on a miss.
        """
        self.cache = cache if cache is not None else AssetCache()
        self._http = http if http is not None else ArtworkHTTP()
        self._owns_http = http is None
        self._limit = asyncio.Semaphore(8)
        self._pending: set[asyncio.Task[object]] = set()
        self._shutdown: asyncio.Task[None] | None = None

    async def _image(self, url: str, revision: str | None) -> bytes | None:
        async def fetch(source: str) -> Download:
            async with self._limit:
                return await self._http.fetch(source, revision=revision)

        try:
            return await self.cache.get_or_fetch(url, fetch)
        except AssetError:
            # Public artwork is optional. A group may have another source.
            return None

    def _track(self, task: asyncio.Task[_T]) -> asyncio.Task[_T]:
        self._pending.add(task)
        task.add_done_callback(self._finished)
        return task

    def _finished(self, task: asyncio.Task[object]) -> None:
        self._pending.discard(task)
        if not task.cancelled():
            task.exception()  # The original requester may have been cancelled.

    async def prepare(
        self, groups: Iterable[tuple[str, ...]], *, revision: str | None = None
    ) -> dict[str, bytes]:
        """Prepare the first available public image from each group of alternatives.

        Args:
            groups: Candidate URLs in preference order for each visible sprite.
            revision: Exact optimizer revision permitted for benchmark artwork.

        Returns:
            Validated, encoded images indexed by the original URL. Missing or
            unsupported artwork is omitted so the layout can draw its fallback.

        Raises:
            ClientClosedError: The manager is closing or closed.
        """
        if self._shutdown is not None:
            raise ClientClosedError("The asset manager is closed.")
        tasks: dict[str, asyncio.Task[bytes | None]] = {}
        images: dict[str, bytes] = {}

        async def resolve(group: tuple[str, ...]) -> None:
            for url in group:
                if not _allowed(url, revision=revision):
                    continue
                if url not in tasks:
                    tasks[url] = self._track(
                        asyncio.create_task(self._image(url, revision))
                    )
                content = await asyncio.shield(tasks[url])
                if content is not None:
                    images[url] = content
                    return

        # Draining must cover the whole group, including any fallback started
        # after close() was called, plus downloads shielded from cancellation.
        await asyncio.gather(
            *(
                self._track(asyncio.create_task(resolve(group)))
                for group in dict.fromkeys(groups)
            )
        )
        return images

    async def _drain(self) -> None:
        while self._pending:
            await asyncio.gather(*self._pending, return_exceptions=True)
        if self._owns_http:
            await self._http.close()

    async def close(self) -> None:
        """Finish outstanding downloads and close only the owned HTTP session."""
        if self._shutdown is None:
            self._shutdown = asyncio.create_task(self._drain())
        await asyncio.shield(self._shutdown)
