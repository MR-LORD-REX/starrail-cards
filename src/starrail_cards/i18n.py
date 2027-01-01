"""Translate renderer-owned text using the SDK language of the current card."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from contextlib import nullcontext
from functools import lru_cache, wraps
from importlib.resources import files
from inspect import iscoroutinefunction, signature
from types import MappingProxyType

from hoyo.core.locale import Language

from .fonts import current_language, font_language, language_is_set

LOCALE = files("starrail_cards") / "locales"
MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


@lru_cache(maxsize=32)
def catalog(language: Language | str) -> Mapping[str, str]:
    """Load the immutable UI messages for an SDK locale.

    Args:
        language: Language enum, Enka key or HoYoLAB language code.

    Returns:
        A mapping from English message templates to translated templates.
    """
    code = Language.parse(language).value
    return MappingProxyType(json.loads((LOCALE / f"{code}.json").read_text(encoding="utf-8")))


def tr(key: str, **values: object) -> str:
    """Translate explicit UI keys only. Never look up user or game text."""
    template = catalog(current_language()).get(key, key)
    return template.format(**values) if values else template


def _field(source, key):
    return (
        source.get(key) if isinstance(source, Mapping) else getattr(source, key, None)
    )


def _language(source):
    """Read typed SDK responses, saved JSON, profile pages and banner schedules."""
    roster = _field(source, "roster")
    if roster is not None:
        source = roster
    return _field(_field(source, "meta"), "language") or _field(source, "language")


def localized(render):
    """Select the explicit lang= override, the outer language or SDK metadata."""
    parameter = next(iter(signature(render).parameters))

    def context(args, kwargs):
        language = kwargs.get("lang")
        if language is None and not language_is_set():
            language = _language(args[0] if args else kwargs.get(parameter))
        return font_language(language) if language is not None else nullcontext()

    if iscoroutinefunction(render):

        @wraps(render)
        async def async_wrapper(*args, **kwargs):
            with context(args, kwargs):
                return await render(*args, **kwargs)

        return async_wrapper

    @wraps(render)
    def wrapper(*args, **kwargs):
        with context(args, kwargs):
            return render(*args, **kwargs)

    return wrapper


def date_text(value, *, year: bool = True) -> str:
    """Format the supplied calendar date without changing its server time zone."""
    month = tr(MONTHS[value.month - 1])
    if year:
        return tr("{month} {day}, {year}", month=month, day=value.day, year=value.year)
    return tr("{month} {day}", month=month, day=value.day)


def duration_text(seconds: float, *, precise: bool = False) -> str:
    """Show two countdown units, or the full recovery time rounded up to seconds."""
    seconds = max(0, seconds)
    if precise:
        hours, remainder = divmod(math.ceil(seconds), 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return tr(
                "{hours}h {minutes:02}m {seconds:02}s",
                hours=hours,
                minutes=minutes,
                seconds=seconds,
            )
        if minutes:
            return tr("{minutes}m {seconds:02}s", minutes=minutes, seconds=seconds)
        return tr("{seconds}s", seconds=seconds)

    hours, minutes = divmod(int(seconds // 60), 60)
    days, hours = divmod(hours, 24)
    if days:
        return tr("{days}d {hours:02}h", days=days, hours=hours)
    if hours:
        return tr("{hours}h {minutes:02}m", hours=hours, minutes=minutes)
    return tr("{minutes}m", minutes=minutes) if minutes else tr("<1m")
