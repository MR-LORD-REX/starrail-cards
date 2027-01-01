"""Shared ownership and validation for the two card providers."""

from __future__ import annotations

from types import TracebackType
from typing import Any, Generic, Self, TypeVar

import hsr_opt
from hoyo import AssetPolicy, EnkaHSRClient, HSRClient, Language
from hoyo.games.hsr.parsers.characters import validate_character_id
from pydantic import ValidationError

from ..cache import AssetCache
from ..cards import RenderOptions
from ..errors import CardOptionError
from ..models.options import CharacterOptions
from ..optimizer import _validate_benchmark_target
from ..pipeline import _Pipeline

_ClientT = TypeVar("_ClientT", EnkaHSRClient, HSRClient)
_SettingsT = TypeVar("_SettingsT", bound=RenderOptions)


def _settings(model: type[_SettingsT], **kwargs: Any) -> _SettingsT:
    try:
        return model(**kwargs)
    except ValidationError as exc:
        details = exc.errors(include_input=False, include_context=False, include_url=False)
        first = details[0]
        field = ".".join(map(str, first["loc"])) or "card options"
        raise CardOptionError(f"Invalid {field}. {first['msg']}") from None


def _character_settings(provider: str, character_id: int | str, **kwargs: Any) -> CharacterOptions:
    options = _settings(CharacterOptions, **kwargs)
    if options.benchmark:
        _validate_benchmark_target(provider, validate_character_id(character_id), options)
    return options


def _asset_policy(value: AssetPolicy) -> AssetPolicy:
    # The SDK uses equality against STRICT. A typo would silently opt into
    # partial builds, so validate before forwarding this switch.
    try:
        return AssetPolicy(value)
    except (ValueError, TypeError):
        raise CardOptionError("asset_policy must be STRICT or BEST_EFFORT.") from None


def _language(sdk: EnkaHSRClient | HSRClient | None, lang: Language | str | None) -> Language:
    if sdk is None:
        return Language.parse(lang) if lang is not None else Language.ENGLISH
    actual = Language.parse(sdk.lang)
    if lang is not None and actual != Language.parse(lang):
        raise CardOptionError("lang must match the injected SDK client's language.")
    return actual


class _CardClient(_Pipeline, Generic[_ClientT]):
    def __init__(
        self, sdk: _ClientT, owned: bool, cache: AssetCache | None, optimizer: hsr_opt.Client | None,
    ) -> None:
        super().__init__(cache, optimizer)
        self._sdk: _ClientT = sdk
        self._owned = owned
        self.cache = self.assets.cache

    async def __aenter__(self) -> Self:
        """Enter the asynchronous client context.

        Returns:
            This client, ready to generate cards.

        Raises:
            ClientClosedError: The client is closing or closed.
        """
        self._check_open()
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Drain requests and close owned resources on exit.

        Args:
            exc_type: Type of the exception leaving the context, if any.
            exc: Original exception, if any. It propagates to the caller.
            traceback: Original traceback, if any.
        """
        await self.close()

    async def _close_resources(self) -> None:
        try:
            await super()._close_resources()
        finally:
            if self._owned:
                await self._sdk.close()
