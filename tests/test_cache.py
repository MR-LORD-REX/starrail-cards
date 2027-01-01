"""Offline checks for persistent artwork caching and concurrent use."""

import asyncio
import hashlib
import os
import struct
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, call

import pytest
from PIL import Image

from starrail_cards import cache as cache_module
from starrail_cards.cache import AssetCache, Download
from starrail_cards.errors import AssetError

URL = "https://enka.network/ui/hsr/SpriteOutput/avatar.png"


@pytest.fixture
def png():
    output = BytesIO()
    Image.new("RGB", (3, 2), "purple").save(output, "PNG")
    return output.getvalue()


@pytest.mark.parametrize(
    "options",
    [
        {"ttl": -1},
        {"ttl": float("nan")},
        {"ttl": float("inf")},
        {"max_bytes": -1},
        {"max_bytes": True},
        {"max_bytes": 1.5},
    ],
)
def test_invalid_limits(options):
    with pytest.raises(ValueError):
        AssetCache(**options)


async def test_lazy_root_and_persistent_url_keys(tmp_path, monkeypatch, png):
    monkeypatch.chdir(tmp_path)
    cache = AssetCache()
    assert cache.root == tmp_path.resolve() / ".starrail_cache"
    assert not cache.root.exists()
    monkeypatch.chdir(tmp_path.parent)
    fetch = AsyncMock(return_value=png)
    url = URL + "?variant=small&text=example"
    assert await cache.get_or_fetch(url + "#fragment", fetch) == png
    digest = hashlib.sha256(url.encode()).hexdigest()
    entry = cache.root / "images" / "v1" / digest[:2] / (digest + ".bin")
    assert [p for p in cache.root.rglob("*") if p.is_file()] == [entry]
    assert b"example" not in entry.read_bytes()

    reopened = AssetCache(cache.root)
    assert await reopened.get_or_fetch(url + "#other", fetch) == png
    reordered = URL + "?text=example&variant=small"
    assert await reopened.get_or_fetch(reordered, fetch) == png
    assert fetch.await_args_list == [call(url), call(reordered)]


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///avatar.png",
        "http://example.com/avatar.png",
        "https:///avatar.png",
        "https://user:secret@example.com/avatar.png",
        "https://example.com:8443/avatar.png",
        "https://example.com:invalid/avatar.png",
        URL + "\n",
    ],
)
async def test_invalid_url_never_reaches_fetcher(tmp_path, bad_url):
    fetch = AsyncMock()
    with pytest.raises(AssetError) as exc:
        await AssetCache(tmp_path).get_or_fetch(bad_url, fetch)
    assert "secret" not in str(exc.value)
    fetch.assert_not_awaited()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("damage", ["truncated", "checksum", "magic", "expiry"])
async def test_bad_entry_is_replaced(tmp_path, png, damage):
    cache = AssetCache(tmp_path)
    fetch = AsyncMock(return_value=png)
    await cache.get_or_fetch(URL, fetch)
    (entry,) = tmp_path.rglob("*.bin")
    original = entry.read_bytes()
    damaged = {
        "truncated": b"broken",
        "checksum": original[:-1] + bytes([original[-1] ^ 1]),
        "magic": b"????" + original[4:],
        "expiry": original[:4] + struct.pack("!d", float("nan")) + original[12:],
    }
    entry.write_bytes(damaged[damage])
    assert await cache.get_or_fetch(URL, fetch) == png
    assert entry.read_bytes().endswith(png)
    assert await AssetCache(tmp_path).get_or_fetch(URL, fetch) == png
    assert fetch.await_count == 2


@pytest.mark.parametrize("max_age, lifetime", [(None, 10), (3, 3), (20, 20)])
async def test_server_lifetime_and_fallback_ttl(
    tmp_path, monkeypatch, png, max_age, lifetime
):
    now = 1000
    monkeypatch.setattr(cache_module, "time", SimpleNamespace(time=lambda: now))
    cache = AssetCache(tmp_path, ttl=10)
    fetch = AsyncMock(return_value=Download(png, max_age))
    await cache.get_or_fetch(URL, fetch)
    now += lifetime - 0.1
    assert await cache.get_or_fetch(URL, fetch) == png
    fetch.assert_awaited_once()
    now += 1
    assert await cache.get_or_fetch(URL, fetch) == png
    assert fetch.await_count == 2


@pytest.mark.parametrize(
    "options, max_age",
    [
        ({"max_bytes": 0}, None),
        ({"max_bytes": 1}, None),
        ({"ttl": 0}, None),
        ({}, 0),
        ({}, -1),
        ({}, float("nan")),
    ],
)
async def test_noncacheable_images_still_return_bytes(tmp_path, png, options, max_age):
    fetch = AsyncMock(return_value=Download(png, max_age))
    cache = AssetCache(tmp_path, **options)
    for _ in range(2):
        assert await cache.get_or_fetch(URL, fetch) == png
    assert fetch.await_count == 2
    assert not list(tmp_path.iterdir())


async def test_zero_budget_skips_preexisting_entries(tmp_path, png):
    await AssetCache(tmp_path).get_or_fetch(URL, AsyncMock(return_value=png))
    (entry,) = tmp_path.rglob("*.bin")
    original = entry.read_bytes()
    cache = AssetCache(tmp_path, max_bytes=0)
    fetch = AsyncMock(return_value=png)
    assert await cache.get_or_fetch(URL, fetch) == png
    fetch.assert_awaited_once_with(URL)
    assert entry.read_bytes() == original


async def test_zero_budget_still_validates_images(tmp_path):
    fetch = AsyncMock(return_value=b"not an image")
    with pytest.raises(AssetError):
        await AssetCache(tmp_path, max_bytes=0).get_or_fetch(URL, fetch)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
async def test_reuses_original_encoded_image_bytes(tmp_path, fmt):
    buffer = BytesIO()
    Image.new("RGB", (5, 3), "green").save(buffer, fmt)
    content = buffer.getvalue()
    fetch = AsyncMock(return_value=content)
    cache = AssetCache(tmp_path)
    for _ in range(2):
        assert await cache.get_or_fetch(URL, fetch) == content
    fetch.assert_awaited_once_with(URL)


@pytest.mark.parametrize("concurrent", [True, False])
async def test_instances_share_disk_budget(tmp_path, png, concurrent):
    fetch = AsyncMock(return_value=png)
    await AssetCache(tmp_path).get_or_fetch(URL, fetch)
    (entry,) = tmp_path.rglob("*.bin")
    budget = 2 * entry.stat().st_size
    instances = [AssetCache(tmp_path, max_bytes=budget) for _ in range(2)]

    async def request(index):
        url = URL + f"?variant={index}"
        assert await instances[index % 2].get_or_fetch(url, fetch) == png

    await request(0)
    await request(1)
    if concurrent:
        await asyncio.gather(*(request(index) for index in range(2, 12)))
    else:
        await request(2)
    files = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert len(files) == 2
    assert sum(path.stat().st_size for path in files) == budget
    assert all(path.read_bytes().endswith(png) for path in files)


async def test_budget_evicts_old_entries_and_preserves_unrelated_files(tmp_path, png):
    fetch = AsyncMock(return_value=png)
    await AssetCache(tmp_path).get_or_fetch(URL, fetch)
    (entry,) = tmp_path.rglob("*.bin")
    os.utime(entry, (1000, 1000))
    other = entry.with_name("unrelated.bin")
    other.write_bytes(b"untouched")
    cache = AssetCache(tmp_path, max_bytes=entry.stat().st_size)
    url = URL + "?variant=large"
    await cache.get_or_fetch(url, fetch)
    assert not entry.exists()
    assert other.read_bytes() == b"untouched"
    assert await cache.get_or_fetch(url, fetch) == png
    assert fetch.await_count == 2


async def test_unwritable_root_warns_once_and_uses_memory(tmp_path, png):
    root = tmp_path / "file"
    root.write_bytes(b"existing")
    cache = AssetCache(root)
    fetch = AsyncMock(return_value=png)
    with pytest.warns(RuntimeWarning, match="memory") as warnings:
        results = await asyncio.gather(
            cache.get_or_fetch(URL, fetch), cache.get_or_fetch(URL + "?second", fetch)
        )
    assert results == [png, png]
    assert len(warnings) == 1
    assert await cache.get_or_fetch(URL, fetch) == png
    assert fetch.await_count == 2
    assert root.read_bytes() == b"existing"


@pytest.mark.parametrize(
    "kind", ["empty", "json", "gif", "animated", "encoded", "pixels", "truncated_png"]
)
async def test_invalid_downloads_are_never_persisted(tmp_path, monkeypatch, png, kind):
    content = png
    if kind == "empty":
        content = b""
    elif kind == "json":
        content = b'{"private":"account"}'
    elif kind in {"gif", "animated"}:
        output = BytesIO()
        first = Image.new("RGB", (2, 2), "purple")
        second = Image.new("RGB", (2, 2), "blue")
        if kind == "gif":
            first.save(output, "GIF")
        else:
            first.save(output, "PNG", save_all=True, append_images=[second])
        content = output.getvalue()
    elif kind == "encoded":
        monkeypatch.setattr(cache_module, "MAX_IMAGE_BYTES", len(png) - 1)
    elif kind == "pixels":
        monkeypatch.setattr(cache_module, "MAX_IMAGE_PIXELS", 5)
    elif kind == "truncated_png":
        # A missing IEND chunk leaves the pixels decodable but the PNG incomplete.
        content = png[:-12]
    with pytest.raises(AssetError):
        await AssetCache(tmp_path).get_or_fetch(URL, AsyncMock(return_value=content))
    assert not list(tmp_path.iterdir())


async def test_waiter_cancellation_leaves_shared_fetch_running(tmp_path, png):
    cache = AssetCache(tmp_path, max_bytes=0)
    started, release = asyncio.Event(), asyncio.Event()

    async def download(url):
        started.set()
        await release.wait()
        return png

    fetch = AsyncMock(side_effect=download)
    async with asyncio.timeout(10):
        leader = asyncio.create_task(cache.get_or_fetch(URL, fetch))
        await started.wait()
        followers = [
            asyncio.create_task(cache.get_or_fetch(URL, fetch)) for _ in range(8)
        ]
        await asyncio.sleep(0)
        leader.cancel()
        with pytest.raises(asyncio.CancelledError):
            await leader
        release.set()
        assert await asyncio.gather(*followers) == [png] * len(followers)
    fetch.assert_awaited_once_with(URL)


async def test_different_urls_can_download_concurrently(tmp_path, png):
    cache = AssetCache(tmp_path)
    both_started = asyncio.Barrier(2)

    async def download(url):
        await both_started.wait()
        return png

    async with asyncio.timeout(10):
        results = await asyncio.gather(
            cache.get_or_fetch(URL, download),
            cache.get_or_fetch(URL + "?variant=large", download),
        )
    assert results == [png, png]
    assert len(list(tmp_path.rglob("*.bin"))) == 2


@pytest.mark.parametrize("error", [AssetError, asyncio.CancelledError])
async def test_shared_failure_clears_pending_for_retry(tmp_path, png, error):
    cache = AssetCache(tmp_path)
    fetch = AsyncMock(side_effect=[error(), png])
    async with asyncio.timeout(10):
        results = await asyncio.gather(
            *(cache.get_or_fetch(URL, fetch) for _ in range(4)), return_exceptions=True
        )
        assert all(isinstance(result, error) for result in results)
        fetch.assert_awaited_once()
        assert await cache.get_or_fetch(URL, fetch) == png
        assert fetch.await_count == 2


@pytest.mark.parametrize("fail_creation", [False, True])
async def test_producer_stopped_before_first_step_is_retryable(
    tmp_path, monkeypatch, png, fail_creation
):
    cache = AssetCache(tmp_path)
    fetch = AsyncMock(return_value=png)
    create_task = asyncio.create_task

    def stop_producer(coro):
        if fail_creation:
            raise RuntimeError("Task factory failed")
        task = create_task(coro)
        task.cancel()
        return task

    expected = RuntimeError if fail_creation else asyncio.CancelledError
    async with asyncio.timeout(5):
        with monkeypatch.context() as patch:
            patch.setattr(asyncio, "create_task", stop_producer)
            with pytest.raises(expected):
                await cache.get_or_fetch(URL, fetch)
        fetch.assert_not_awaited()
        assert await cache.get_or_fetch(URL, fetch) == png
        fetch.assert_awaited_once_with(URL)


async def test_one_fetch_across_threads_and_event_loops(tmp_path, png):
    cache = AssetCache(tmp_path, max_bytes=0)
    started, release = asyncio.Event(), asyncio.Event()
    joined = asyncio.Event()
    main_loop = asyncio.get_running_loop()

    async def download(url):
        started.set()
        await release.wait()
        return png

    async def follow():
        other_fetch = AsyncMock(side_effect=AssertionError("Duplicate download"))
        task = asyncio.create_task(cache.get_or_fetch(URL, other_fetch))
        await asyncio.sleep(0)
        main_loop.call_soon_threadsafe(joined.set)
        return await asyncio.wait_for(task, timeout=10)

    async with asyncio.timeout(15):
        leader = asyncio.create_task(cache.get_or_fetch(URL, download))
        await started.wait()
        follower = asyncio.create_task(asyncio.to_thread(asyncio.run, follow()))
        try:
            await asyncio.wait_for(joined.wait(), timeout=5)
        finally:
            release.set()
        assert await asyncio.gather(leader, follower) == [png, png]
