"""Anonymous artwork transport tests using only scripted responses."""

import asyncio
from email.utils import formatdate
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call

import aiohttp
import pytest
from multidict import CIMultiDict

from starrail_cards import http
from starrail_cards.cache import Download
from starrail_cards.errors import AssetError
from starrail_cards.http import ArtworkHTTP

URL = "https://enka.network/ui/hsr/SpriteOutput/avatar.png?variant=small"
REVISION = "abcde12345" * 4
OPTIMIZER = (
    f"https://raw.githubusercontent.com/fribbels/hsr-optimizer/{REVISION}"
    "/public/assets/icon/avatar/123.webp"
)
NOW = 1_700_000_000


class Response:
    def __init__(self, status=200, *, headers=None, length=None, chunks=(b"ab", b"cd")):
        self.status = status
        self.headers = headers or {}
        self.content_length = length
        self.content = self
        self.chunks = chunks
        self.consumed = 0
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.closed = True

    async def iter_chunked(self, size):
        assert 0 < size <= 64 * 1024
        for chunk in self.chunks:
            self.consumed += 1
            if isinstance(chunk, BaseException):
                raise chunk
            yield chunk


@pytest.fixture
def network(monkeypatch):
    """Replace both session and connector factories to prevent live I/O."""
    session = SimpleNamespace(get=Mock(), close=AsyncMock())
    factory = Mock(return_value=session)
    connector = Mock()
    sleep = AsyncMock()
    monkeypatch.setattr(http.aiohttp, "ClientSession", factory)
    monkeypatch.setattr(http.aiohttp, "TCPConnector", connector)
    monkeypatch.setattr(http, "asyncio", SimpleNamespace(sleep=sleep))
    monkeypatch.setattr(http, "time", SimpleNamespace(time=lambda: NOW))
    return SimpleNamespace(
        get=session.get,
        close=session.close,
        factory=factory,
        connector=connector,
        sleep=sleep,
    )


async def test_lazy_reused_anonymous_session_and_close(network):
    client = ArtworkHTTP()
    network.factory.assert_not_called()
    first, second = Response(), Response()
    network.get.side_effect = [first, second]
    for _ in range(2):
        assert await client.fetch(URL) == Download(b"abcd")
    assert first.closed and second.closed
    network.factory.assert_called_once()
    network.connector.assert_called_once_with(limit=8, limit_per_host=6)
    kwargs = network.factory.call_args.kwargs
    assert kwargs["connector"] is network.connector.return_value
    assert kwargs["trust_env"] is False
    assert isinstance(kwargs["cookie_jar"], aiohttp.DummyCookieJar)
    assert kwargs["headers"] == {"Accept": "image/png, image/jpeg, image/webp"}
    assert not kwargs.get("auth")
    timeout = kwargs["timeout"]
    assert 0 < timeout.connect < timeout.total
    assert 0 < timeout.sock_read < timeout.total
    assert network.get.call_args_list == [call(URL, allow_redirects=False)] * 2
    await client.close()
    network.close.assert_awaited_once()
    with pytest.raises(AssetError, match="closed"):
        await client.fetch(URL)
    assert network.get.call_count == 2


async def test_close_before_first_use(network):
    client = ArtworkHTTP()
    await client.close()
    await client.close()
    with pytest.raises(AssetError, match="closed"):
        await client.fetch(URL)
    network.factory.assert_not_called()


@pytest.mark.parametrize(
    "url",
    [
        URL,
        "https://act-webstatic.hoyoverse.com/darkmatter/hkrpg/a.jpg",
        "https://act-webstatic.hoyoverse.com/game_record/hkrpg/a.jpeg",
        "https://fastcdn.hoyoverse.com/static-resource-v2/a.webp",
        "https://fastcdn.hoyoverse.com/mi18n/bbs_oversea/a.PNG",
        OPTIMIZER,
    ],
)
async def test_public_sources(network, url):
    network.get.return_value = Response()
    assert await ArtworkHTTP().fetch(url, revision=REVISION) == Download(b"abcd")
    network.get.assert_called_once_with(url, allow_redirects=False)


@pytest.mark.parametrize(
    "url, revision",
    [
        (URL.replace("https", "http"), None),
        (URL.replace("enka.network", "enka.network.example.org"), None),
        (URL.replace("enka.network", "user:secret@enka.network"), None),
        (URL.replace("enka.network", "enka.network:8080"), None),
        (URL.replace("SpriteOutput", "private"), None),
        (URL.replace("avatar", "../avatar"), None),
        (URL.replace("avatar", "%2e%2e%2favatar"), None),
        (URL.replace("avatar", "%252e%252e%252favatar"), None),
        (URL.replace("avatar", "%5cavatar"), None),
        (URL.replace(".png", ".json"), None),
        (OPTIMIZER, None),
        (OPTIMIZER, "f" * 40),
        (OPTIMIZER.replace(REVISION, "main"), "main"),
        (OPTIMIZER.replace("avatar", "private"), REVISION),
    ],
)
async def test_disallowed_sources_never_open_session(network, url, revision):
    with pytest.raises(AssetError, match="Unsupported") as exc:
        await ArtworkHTTP().fetch(url, revision=revision)
    assert url not in str(exc.value)
    assert "secret" not in str(exc.value)
    network.factory.assert_not_called()


@pytest.mark.parametrize(
    "headers, max_age",
    [
        ({}, None),
        ({"Cache-Control": "public"}, None),
        ({"Cache-Control": 'public, MAX-AGE="50"', "Age": "12"}, 38),
        ({"Cache-Control": "max-age=1", "Age": "20"}, 0),
        ({"Cache-Control": "max-age=60, no-cache"}, 0),
        ({"Cache-Control": "no-store, max-age=60"}, 0),
        (
            CIMultiDict(
                [("Cache-Control", "max-age=60"), ("cache-control", "no-store")]
            ),
            0,
        ),
        (
            CIMultiDict([("Cache-Control", "public"), ("Cache-Control", "max-age=60")]),
            60,
        ),
        ({"Cache-Control": "Private, max-age=60"}, 0),
        ({"Cache-Control": "max-age=invalid"}, 0),
        ({"Cache-Control": "max-age=1e3"}, 0),
        ({"Cache-Control": "max-age=0, max-age=60"}, 0),
        (
            {"Cache-Control": "max-age=60", "Date": formatdate(NOW - 40, usegmt=True)},
            20,
        ),
        (
            {
                "Date": formatdate(NOW - 20, usegmt=True),
                "Expires": formatdate(NOW + 30, usegmt=True),
                "Age": "35",
            },
            15,
        ),
        ({"Expires": formatdate(NOW + 30, usegmt=True)}, 30),
        ({"Expires": formatdate(NOW - 10, usegmt=True)}, 0),
        ({"Expires": "invalid"}, 0),
    ],
)
async def test_response_freshness(network, headers, max_age):
    network.get.return_value = Response(headers=headers)
    assert await ArtworkHTTP().fetch(URL) == Download(b"abcd", max_age)


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 504])
async def test_transient_status_retries_with_backoff(network, status):
    responses = [Response(status), Response(status), Response()]
    network.get.side_effect = responses
    assert await ArtworkHTTP().fetch(URL) == Download(b"abcd")
    assert network.sleep.await_args_list == [call(0.35), call(0.70)]
    assert all(response.closed for response in responses)


@pytest.mark.parametrize(
    "retry_after, delay",
    [
        ("3", 3),
        (formatdate(NOW + 8, usegmt=True), 8),
        ("invalid", 0.35),
    ],
)
async def test_retry_after(network, retry_after, delay):
    network.get.side_effect = [
        Response(429, headers={"Retry-After": retry_after}),
        Response(),
    ]
    assert await ArtworkHTTP().fetch(URL) == Download(b"abcd")
    network.sleep.assert_awaited_once_with(delay)


async def test_long_retry_after_cannot_be_shortened(network):
    response = Response(429, headers={"Retry-After": "60"})
    network.get.return_value = response
    with pytest.raises(AssetError):
        await ArtworkHTTP().fetch(URL)
    assert response.closed
    network.get.assert_called_once()
    network.sleep.assert_not_awaited()


@pytest.mark.parametrize("status", [301, 302, 307, 308, 400, 401, 403, 404])
async def test_redirects_and_permanent_errors_stop_immediately(network, status):
    response = Response(status, headers={"Location": "https://example.org/secret"})
    network.get.return_value = response
    with pytest.raises(AssetError, match=str(status)) as exc:
        await ArtworkHTTP().fetch(URL + "&token=secret")
    assert "secret" not in str(exc.value)
    assert response.closed and response.consumed == 0
    network.get.assert_called_once()
    network.sleep.assert_not_awaited()


async def test_timeout_and_client_errors_are_bounded_and_sanitized(network):
    network.get.side_effect = [
        TimeoutError("secret"),
        aiohttp.ClientError("secret"),
        TimeoutError("secret"),
    ]
    with pytest.raises(AssetError) as exc:
        await ArtworkHTTP().fetch(URL + "&token=secret")
    assert "secret" not in str(exc.value)
    assert exc.value.__context__ is None
    assert network.get.call_count == 3
    assert network.sleep.await_args_list == [call(0.35), call(0.70)]


async def test_retry_discards_partial_body(network):
    failed = Response(chunks=(b"partial", aiohttp.ClientPayloadError()))
    network.get.side_effect = [failed, Response()]
    assert await ArtworkHTTP().fetch(URL) == Download(b"abcd")
    assert failed.closed
    network.sleep.assert_awaited_once_with(0.35)


async def test_stream_cancellation_releases_response_without_retry(network):
    response = Response(chunks=(b"part", asyncio.CancelledError()))
    network.get.return_value = response
    with pytest.raises(asyncio.CancelledError):
        await ArtworkHTTP().fetch(URL)
    assert response.closed
    network.get.assert_called_once()
    network.sleep.assert_not_awaited()


@pytest.mark.parametrize("length, consumed", [(5, 0), (None, 2), (1, 2)])
async def test_declared_and_streamed_size_limits(
    network, monkeypatch, length, consumed
):
    monkeypatch.setattr(http, "MAX_IMAGE_BYTES", 4)
    response = Response(length=length, chunks=(b"ab", b"cde", b"more"))
    network.get.return_value = response
    with pytest.raises(AssetError, match="size limit"):
        await ArtworkHTTP().fetch(URL)
    assert response.closed and response.consumed == consumed
    network.get.assert_called_once()
    network.sleep.assert_not_awaited()
