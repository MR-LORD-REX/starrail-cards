"""Anonymous, bounded transport exclusively for public game artwork."""

from __future__ import annotations

import asyncio
import math
import re
import time
from collections.abc import Mapping
from datetime import UTC
from email.utils import parsedate_to_datetime
from urllib.parse import unquote, urlsplit

import aiohttp

from .cache import MAX_IMAGE_BYTES, Download, _image_url
from .errors import AssetError

_CDN_PATHS = {
    "enka.network": ("/ui/hsr/SpriteOutput/",),
    "act-webstatic.hoyoverse.com": ("/darkmatter/hkrpg/", "/game_record/hkrpg/"),
    "fastcdn.hoyoverse.com": ("/static-resource-v2/", "/mi18n/bbs_oversea/"),
}
_OPTIMIZER = re.compile(
    r"/fribbels/hsr-optimizer/(?P<revision>[0-9a-f]{40})/public/assets/"
    r"(?:(?:icon/(?:avatar|light_cone|relic|property)|image/light_cone_portrait)/"
    r"[A-Za-z0-9_]+|misc/blank)\.webp"
)
_RETRY = {408, 429, 500, 502, 503, 504}


def _allowed(url: str, *, revision: str | None = None) -> bool:
    try:
        parsed = urlsplit(_image_url(url))
    except AssetError:
        return False
    if parsed.hostname == "raw.githubusercontent.com":
        match = _OPTIMIZER.fullmatch(parsed.path)
        return bool(match and revision == match["revision"])
    path = unquote(parsed.path)
    return (
        path.startswith(_CDN_PATHS.get(parsed.hostname or "", ()))
        and path.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
        and "\\" not in path
        and "%" not in path
        and ".." not in path.split("/")
    )


def _http_date(value: str) -> float | None:
    if not value:
        return None
    try:
        date = parsedate_to_datetime(value)
        if date.tzinfo is None:
            date = date.replace(tzinfo=UTC)
        return date.timestamp()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def _delta_seconds(value: str) -> float | None:
    value = value.strip()
    if not value.isascii() or not value.isdecimal():
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _retry_after(value: str) -> float | None:
    try:
        seconds = float(value)
        if math.isfinite(seconds):
            return max(0, seconds)
    except ValueError:
        pass
    date = _http_date(value)
    return max(0, date - time.time()) if date is not None else None


def _freshness(headers: Mapping[str, str]) -> float | None:
    fields = {}
    # aiohttp retains repeated fields. A later line can forbid storage even
    # when the first one advertises a positive max-age.
    control = ",".join(v for k, v in headers.items() if k.lower() == "cache-control")
    for entry in control.split(","):
        key, _, value = entry.strip().lower().partition("=")
        key = key.strip()
        if key == "max-age" and key in fields:
            return 0
        fields[key] = value.strip(' "')
    if {"no-cache", "no-store", "private"} & fields.keys():
        return 0
    now = time.time()
    date = _http_date(headers.get("Date", ""))
    origin = now if date is None else date
    age = max(now - origin, _delta_seconds(headers.get("Age", "0")) or 0)
    if "max-age" in fields:
        lifetime = _delta_seconds(fields["max-age"]) or 0
        return max(0, lifetime - age)
    if "Expires" in headers:
        expires = _http_date(headers["Expires"])
        return max(0, expires - origin - age) if expires is not None else 0
    return None


class ArtworkHTTP:
    """Reuse one cookie-free aiohttp session per card client."""

    def __init__(self) -> None:
        """Create the transport without opening a session or requiring a running loop."""
        self._session: aiohttp.ClientSession | None = None
        self._closed = False

    def _get_session(self) -> aiohttp.ClientSession:
        if self._closed:
            raise AssetError("The artwork transport is closed.")
        if self._session is None:
            self._session = aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(limit=8, limit_per_host=6),
                cookie_jar=aiohttp.DummyCookieJar(),
                headers={"Accept": "image/png, image/jpeg, image/webp"},
                timeout=aiohttp.ClientTimeout(total=25, connect=8, sock_read=12),
                trust_env=False,
            )
        return self._session

    async def fetch(self, url: str, *, revision: str | None = None) -> Download:
        """Download a public asset without forwarding cookies or following redirects.

        Args:
            url: Full allowed CDN URL, including any variant selectors.
            revision: Expected optimizer revision for Fribbels sprites.

        Returns:
            Encoded artwork and optional freshness lifetime in seconds.

        Raises:
            AssetError: If the URL is disallowed or the request fails.
        """
        if not _allowed(url, revision=revision):
            raise AssetError("Unsupported artwork source.")
        session = self._get_session()
        for attempt in range(3):
            delay = 0.35 * 2**attempt
            try:
                async with session.get(url, allow_redirects=False) as response:
                    if response.status == 200:
                        if (response.content_length or 0) > MAX_IMAGE_BYTES:
                            raise AssetError("Image response exceeds the size limit.")
                        content = bytearray()
                        async for chunk in response.content.iter_chunked(64 * 1024):
                            if len(content) + len(chunk) > MAX_IMAGE_BYTES:
                                raise AssetError(
                                    "Image response exceeds the size limit."
                                )
                            content.extend(chunk)
                        return Download(bytes(content), _freshness(response.headers))
                    if response.status not in _RETRY:
                        raise AssetError(
                            f"Artwork request failed with HTTP {response.status}."
                        )
                    wait = _retry_after(response.headers.get("Retry-After", ""))
                    if wait is not None:
                        # Stop instead of retrying sooner than a long requested delay.
                        if wait > 15:
                            break
                        delay = wait
            except (aiohttp.ClientError, TimeoutError):
                pass
            if attempt < 2:
                await asyncio.sleep(delay)
        raise AssetError("Public artwork is unavailable after transient errors.")

    async def close(self) -> None:
        """Close the owned HTTP session, if any."""
        self._closed = True
        if self._session is not None:
            await self._session.close()
