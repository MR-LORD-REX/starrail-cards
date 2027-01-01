"""Thread-safe, loop-independent caching of encoded public images only."""

from __future__ import annotations

import asyncio
import hashlib
import math
import os
import struct
import tempfile
import threading
import time
import warnings
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from concurrent.futures import Future
from dataclasses import dataclass
from functools import partial
from io import BytesIO
from pathlib import Path
from urllib.parse import urldefrag, urlsplit
from weakref import WeakValueDictionary

from PIL import Image

from .errors import AssetError

MAX_IMAGE_BYTES = 16 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
_HEADER = struct.Struct("!4sd32s")
_MAGIC = b"SRC1"


@dataclass(frozen=True)
class Download:
    """Encoded image with an optional server-specified freshness lifetime.

    Attributes:
        content: Original compressed image bytes.
        max_age: Lifetime in seconds, zero to forbid storage or None for cache TTL.
    """

    content: bytes
    max_age: float | None = None


Fetch = Callable[[str], Awaitable[bytes | Download]]


class _DirectoryState:
    """Serialize writes and track disk usage across live caches in this process."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.sizes: dict[Path, tuple[float, int]] | None = None
        self.total = 0


_directories: WeakValueDictionary[Path, _DirectoryState] = WeakValueDictionary()
_directories_lock = threading.Lock()


def _directory_state(directory: Path) -> _DirectoryState:
    with _directories_lock:
        state = _directories.get(directory)
        if state is None:
            state = _DirectoryState()
            _directories[directory] = state
        return state


def _validate(content: bytes) -> None:
    if not isinstance(content, bytes) or not 0 < len(content) <= MAX_IMAGE_BYTES:
        raise AssetError("Artwork is empty or exceeds the encoded size limit.")
    formats = ("JPEG", "PNG", "WEBP")
    try:
        with Image.open(BytesIO(content), formats=formats) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS or getattr(
                image, "is_animated", False
            ):
                raise AssetError("Expected a still image within the pixel limit.")
            # PNG decoding can succeed with missing chunks or bad checksums.
            # Pillow requires a fresh handle after verifying the container.
            image.verify()
        with Image.open(BytesIO(content), formats=formats) as decoded:
            decoded.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise AssetError("Cannot decode the downloaded artwork.") from None


def _image_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        if (
            parts.scheme == "https"
            and parts.hostname
            and parts.username is None
            and parts.password is None
            and parts.port in (None, 443)
            and not any(ord(c) < 32 for c in url)
        ):
            return urldefrag(url).url
    except (ValueError, TypeError):
        pass
    raise AssetError("Expected an HTTPS image URL without credentials.")


class AssetCache:
    """Share image downloads across requests, threads and event loops.

    Instances pointing to the same directory coordinate disk writes in this
    process. Each write applies the writing instance's storage budget. Share
    one instance to also coalesce simultaneous downloads of the same URL.

    Attributes:
        root: Absolute cache directory, defaulting to .starrail_cache under cwd.
        ttl: Fallback freshness lifetime in seconds.
        max_bytes: Combined file size limit in bytes.
    """

    def __init__(
        self,
        root: str | Path | None = None,
        *,
        ttl: float = 7 * 86400,
        max_bytes: int = 512 * 1024 * 1024,
    ) -> None:
        """Configure a lazy disk cache.

        Args:
            root: Directory to store image entries in, resolved once.
            ttl: Seconds to store images with no server freshness information.
            max_bytes: Storage budget, or zero to disable persistent caching.

        Raises:
            ValueError: If storage limits are negative or invalid.
        """
        if (
            not math.isfinite(ttl)
            or ttl < 0
            or type(max_bytes) is not int
            or max_bytes < 0
        ):
            raise ValueError("Cache limits must be finite and nonnegative.")
        self.root = (
            Path(root) if root is not None else Path.cwd() / ".starrail_cache"
        ).resolve()
        self.ttl = ttl
        self.max_bytes = max_bytes
        self._directory = self.root / "images" / "v1"
        self._guard = threading.Lock()
        self._pending: dict[str, Future[bytes]] = {}
        self._tasks: set[asyncio.Task[bytes]] = set()
        self._disk = _directory_state(self._directory)
        self._memory: OrderedDict[str, tuple[float, bytes]] = OrderedDict()
        self._warned = False

    def _path(self, key: str) -> Path:
        return self._directory / key[:2] / f"{key}.bin"

    def _read(self, key: str) -> bytes | None:
        with self._disk.lock:
            fallback = self._memory.get(key)
            if fallback:
                if fallback[0] > time.time():
                    return fallback[1]
                self._memory.pop(key)
            # Close the file before another writer can replace or evict it on Windows.
            try:
                with self._path(key).open("rb") as handle:
                    magic, expiry, digest = _HEADER.unpack(handle.read(_HEADER.size))
                    if (
                        magic != _MAGIC
                        or not math.isfinite(expiry)
                        or expiry <= time.time()
                    ):
                        return None
                    content = handle.read(MAX_IMAGE_BYTES + 1)
            except (OSError, struct.error):
                return None
        if (
            0 < len(content) <= MAX_IMAGE_BYTES
            and hashlib.sha256(content).digest() == digest
        ):
            return content
        return None

    def _prune(self, path: Path, size: int) -> None:
        disk = self._disk
        if disk.sizes is None:
            entries = {}
            for other in self._directory.glob("[0-9a-f][0-9a-f]/*.bin"):
                if (
                    len(other.stem) != 64
                    or other != self._path(other.stem)
                    or not all(c in "0123456789abcdef" for c in other.stem)
                ):
                    continue
                try:
                    info = other.stat()
                    entries[other] = (info.st_mtime, info.st_size)
                except OSError:
                    continue
            disk.sizes = entries
            disk.total = sum(n for _, n in entries.values())
        _, previous = disk.sizes.get(path, (0, 0))
        disk.sizes[path] = time.time(), size
        disk.total += size - previous
        if disk.total <= self.max_bytes:
            return
        for old, (_, count) in sorted(disk.sizes.items(), key=lambda pair: pair[1][0]):
            try:
                old.unlink(missing_ok=True)
            except OSError:
                continue
            disk.total -= count
            del disk.sizes[old]
            if disk.total <= self.max_bytes:
                break

    def _store(self, key: str, download: Download) -> bytes:
        content = download.content
        _validate(content)
        age = self.ttl if download.max_age is None else download.max_age
        size = len(content) + _HEADER.size
        if not math.isfinite(age) or age <= 0 or size > self.max_bytes:
            return content
        path = self._path(key)
        expiry = time.time() + age
        header = _HEADER.pack(_MAGIC, expiry, hashlib.sha256(content).digest())
        with self._disk.lock:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    dir=path.parent, delete=False
                ) as pending:
                    name = Path(pending.name)
                    try:
                        pending.write(header)
                        pending.write(content)
                        pending.close()
                        os.replace(name, path)
                    finally:
                        pending.close()
                        name.unlink(missing_ok=True)
                self._prune(path, size)
            except OSError:
                if not self._warned:
                    self._warned = True
                    warnings.warn(
                        "Image cache is unwritable. Using bounded memory storage.",
                        RuntimeWarning,
                        stacklevel=2,
                    )
                self._memory[key] = expiry, content
                while sum(len(data) for _, data in self._memory.values()) > min(
                    self.max_bytes, 64 * 1024 * 1024
                ):
                    self._memory.popitem(last=False)
        return content

    async def _produce(self, url: str, key: str, fetch: Fetch) -> bytes:
        if self.max_bytes:
            content = await asyncio.to_thread(self._read, key)
            if content is not None:
                return content
        item = await fetch(url)
        download = item if isinstance(item, Download) else Download(item)
        return await asyncio.to_thread(self._store, key, download)

    def _finished(
        self, key: str, result: Future[bytes], task: asyncio.Task[bytes]
    ) -> None:
        # A cancelled task may never have entered _produce, even its finally block.
        with self._guard:
            self._tasks.discard(task)
            del self._pending[key]
        if task.cancelled():
            result.cancel()
        elif (error := task.exception()) is not None:
            result.set_exception(error)
        else:
            result.set_result(task.result())

    async def get_or_fetch(self, url: str, fetch: Fetch) -> bytes:
        """Resolve a public image once, even across concurrent event loops.

        Args:
            url: Full HTTPS URL. The query selects a variant. Fragments are ignored.
            fetch: Async callback taking the URL and returning bytes or a Download.

        Returns:
            Original encoded image bytes. Canceling one waiter leaves others intact.

        Raises:
            AssetError: If the URL or downloaded image is invalid.
        """
        url = _image_url(url)
        key = hashlib.sha256(url.encode("utf-8")).hexdigest()
        with self._guard:
            result = self._pending.get(key)
            if result is None:
                result = Future()
                self._pending[key] = result
                leader = True
            else:
                leader = False
        if leader:
            producer = self._produce(url, key, fetch)
            try:
                task = asyncio.create_task(producer)
            except BaseException as error:
                producer.close()
                with self._guard:
                    del self._pending[key]
                result.set_exception(error)
                raise
            with self._guard:
                self._tasks.add(task)
            task.add_done_callback(partial(self._finished, key, result))
        local = asyncio.wrap_future(result)
        try:
            return await asyncio.shield(local)
        except asyncio.CancelledError:
            # Consume any later error without cancelling another caller's future.
            local.add_done_callback(lambda f: None if f.cancelled() else f.exception())
            raise
