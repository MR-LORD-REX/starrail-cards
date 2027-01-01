"""Selection, sharing and shutdown of optional artwork across card jobs."""

import asyncio
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from PIL import Image
from test_profile import _showcase

from starrail_cards import (
    AssetCache,
    AssetError,
    AssetManager,
    ClientClosedError,
    EnkaCards,
)
from starrail_cards.cache import Download
from starrail_cards.http import ArtworkHTTP

CDN = "https://enka.network/ui/hsr/SpriteOutput/"
FIRST, SECOND, THIRD = (CDN + name + ".png" for name in ("first", "second", "third"))
REVISION = "af" * 20
OPTIMIZER = (
    f"https://raw.githubusercontent.com/fribbels/hsr-optimizer/{REVISION}"
    "/public/assets/icon/avatar/1001.webp"
)


@pytest.fixture
def png():
    output = BytesIO()
    Image.new("RGBA", (64, 64), "navy").save(output, "PNG")
    return output.getvalue()


async def test_artwork_fallback_dedup_and_reuse(tmp_path, png):
    calls = []

    async def fetch(url, *, revision):
        calls.append(url)
        if url == FIRST:
            raise AssetError("unavailable")
        return Download(png)

    cache = AssetCache(tmp_path)
    http = SimpleNamespace(fetch=fetch, close=AsyncMock())
    assets = AssetManager(cache, http=http)
    images = await assets.prepare(
        [(FIRST, SECOND, THIRD), (FIRST, SECOND), (SECOND,), (FIRST,)]
    )
    assert images == {SECOND: png}
    assert sorted(calls) == [FIRST, SECOND]
    assert await assets.prepare([(SECOND, THIRD)]) == {SECOND: png}
    assert len(calls) == 2
    assert len(list(tmp_path.rglob("*.bin"))) == 1
    await assets.close()
    http.close.assert_not_called()
    with pytest.raises(ClientClosedError):
        await assets.prepare([])


async def test_bad_sources_never_reach_cache_and_revision_is_checked_even_on_hits(
    tmp_path, png
):
    cache = AssetCache(tmp_path)
    cache.get_or_fetch = AsyncMock(wraps=cache.get_or_fetch)
    http = SimpleNamespace(fetch=AsyncMock(return_value=Download(png)))
    assets = AssetManager(cache, http=http)
    blocked = [("https://example.org/image.png",), ("file:///a.png",), (OPTIMIZER,)]
    assert await assets.prepare(blocked) == {}
    cache.get_or_fetch.assert_not_called()
    assert await assets.prepare(blocked, revision=REVISION) == {OPTIMIZER: png}
    assert await assets.prepare(blocked, revision="0" * 40) == {}
    assert cache.get_or_fetch.await_count == 1
    http.fetch.assert_awaited_once_with(OPTIMIZER, revision=REVISION)
    await assets.close()


async def test_active_downloads_bounded_across_parallel_jobs(tmp_path, png):
    active = peak = 0

    async def fetch(url, *, revision):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.005)
        active -= 1
        return Download(png)

    assets = AssetManager(AssetCache(tmp_path), http=SimpleNamespace(fetch=fetch))
    jobs = [[(CDN + str(i) + ".png",) for i in range(n, n + 15)] for n in (0, 15)]
    results = await asyncio.gather(*(assets.prepare(group) for group in jobs))
    assert list(map(len, results)) == [15, 15]
    assert 1 < peak <= 8
    await assets.close()


async def test_cancelled_request_and_close_drain_shared_download(
    monkeypatch, tmp_path, png
):
    cache = AssetCache(tmp_path)
    started, release = asyncio.Event(), asyncio.Event()
    calls, closed = [], []

    async def fetch(self, url, *, revision=None):
        calls.append(url)
        started.set()
        await release.wait()
        assert self not in closed
        return Download(png)

    async def close(self):
        closed.append(self)

    monkeypatch.setattr(ArtworkHTTP, "fetch", fetch)
    monkeypatch.setattr(ArtworkHTTP, "close", close)
    data = _showcase()
    data.characters = []
    data.player.icon = FIRST
    sdk = SimpleNamespace(lang="en", fetch_profile=AsyncMock(return_value=data))
    client, second = EnkaCards(sdk, cache=cache), AssetManager(cache)
    request = asyncio.create_task(client.profile_card(data.uid))
    await asyncio.wait_for(started.wait(), 5)
    other = asyncio.create_task(second.prepare([(FIRST,)]))
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await request
    closing = asyncio.create_task(client.close())
    await asyncio.sleep(0)
    assert not closed and not closing.done()
    closing.cancel()
    with pytest.raises(asyncio.CancelledError):
        await closing
    release.set()
    assert await other == {FIRST: png}
    await client.close()
    assert len(closed) == 1 and calls == [FIRST]
    await second.close()
    assert len(closed) == 2


async def test_fallback_for_non_image_response(tmp_path, png):
    http = SimpleNamespace(
        fetch=AsyncMock(side_effect=[Download(b"{}"), Download(png)])
    )
    assets = AssetManager(AssetCache(tmp_path), http=http)
    assert await assets.prepare([(FIRST, SECOND)]) == {SECOND: png}
    assert len(list(tmp_path.rglob("*.bin"))) == 1
    await assets.close()


async def test_close_finishes_alternatives_of_inflight_request(
    monkeypatch, tmp_path, png
):
    started, release = asyncio.Event(), asyncio.Event()
    closed = AsyncMock()

    async def fetch(self, url, *, revision=None):
        if url == FIRST:
            started.set()
            await release.wait()
            raise AssetError("unavailable")
        assert url == SECOND
        closed.assert_not_awaited()
        return Download(png)

    monkeypatch.setattr(ArtworkHTTP, "fetch", fetch)
    monkeypatch.setattr(ArtworkHTTP, "close", closed)
    assets = AssetManager(AssetCache(tmp_path))
    async with asyncio.timeout(5):
        preparing = asyncio.create_task(assets.prepare([(FIRST, SECOND)]))
        await started.wait()
        closing = asyncio.create_task(assets.close())
        await asyncio.sleep(0)
        with pytest.raises(ClientClosedError):
            await assets.prepare([(THIRD,)])
        release.set()
        assert await preparing == {SECOND: png}
        await closing
    closed.assert_awaited_once()
