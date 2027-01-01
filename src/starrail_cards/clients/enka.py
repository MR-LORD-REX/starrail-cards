"""Public Enka profile and character cards."""

from __future__ import annotations

from typing import cast

import hsr_opt
from hoyo import AssetPolicy, EnkaHSRClient, Hoyo, Language
from hoyo.games.hsr.models.characters import EnkaCharacter
from hoyo.games.hsr.models.profile import EnkaProfile
from hsr_opt import BenchmarkResponse
from PIL import Image

from ..cache import AssetCache
from ..models.options import BenchmarkOptions, CardOptions, Focus
from ..models.results import CardResult, ProfileCardResult
from ._base import _asset_policy, _CardClient, _character_settings, _language, _settings


class EnkaCards(_CardClient[EnkaHSRClient]):
    """Generate public cards without a HoYoLAB account.

    Use one event loop per client. Data SDK exceptions propagate unchanged.
    Closing the card client leaves borrowed SDK clients and the image cache usable.

    Attributes:
        enka_hsr: Active SDK client for public showcase data.
        lang: Language selected for the SDK.
        cache: Cache used exclusively for public artwork.
    """

    def __init__(
        self,
        enka_hsr: EnkaHSRClient | None = None,
        *,
        lang: Language | str | None = None,
        cache: AssetCache | None = None,
        optimizer: hsr_opt.Client | None = None,
    ) -> None:
        """Set up the public card provider.

        Args:
            enka_hsr: Optional borrowed EnkaHSR client.
            lang: SDK language. Defaults to English or the borrowed client's language.
            cache: Optional shared image cache.
            optimizer: Optional borrowed scoring client, used only for benchmarks.

        Raises:
            CardOptionError: The requested language conflicts with enka_hsr.
            ConfigurationError: The SDK does not support the requested language.
        """
        self.lang = _language(enka_hsr, lang)
        self.enka_hsr = enka_hsr if enka_hsr is not None else Hoyo.EnkaHSR(lang=self.lang)
        super().__init__(self.enka_hsr, enka_hsr is None, cache, optimizer)

    async def profile_card(
        self,
        uid: int | str,
        *,
        asset_policy: AssetPolicy = AssetPolicy.BEST_EFFORT,
        template: int = 1,
        need_data: bool = False,
    ) -> ProfileCardResult[EnkaProfile]:
        """Render the player's public Enka showcase.

        Args:
            uid: Target game UID.
            asset_policy: SDK metadata policy. The best effort default allows
                incomplete metadata.
            template: Profile layout number, currently 1.
            need_data: Include the original showcase response if True.

        Returns:
            A compact image with all featured character IDs and localized names.

        Raises:
            CardOptionError: The template, metadata policy or showcase identity is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the showcase or its metadata.
            RenderError: The layout could not draw the showcase.
        """
        options = _settings(CardOptions, template=template)
        asset_policy = _asset_policy(asset_policy)
        result = await self._request(
            lambda: self.enka_hsr.fetch_profile(uid, asset_policy=asset_policy),
            options, need_data,
        )
        return cast(ProfileCardResult[EnkaProfile], result)

    async def character_card(
        self,
        uid: int | str,
        character_id: int | str,
        *,
        asset_policy: AssetPolicy = AssetPolicy.STRICT,
        template: int = 1,
        artwork: Image.Image | None = None,
        center: tuple[float, float] | None = None,
        focus: Focus | None = None,
        show_uid: bool = True,
        show_name: bool = True,
        benchmark: bool = False,
        benchmark_options: BenchmarkOptions | None = None,
        benchmark_result: BenchmarkResponse | None = None,
        need_data: bool = False,
    ) -> CardResult[EnkaCharacter]:
        """Render a single publicly featured build.

        Args:
            uid: Target game UID.
            character_id: Exact public character or form ID returned by profile_card.
            asset_policy: SDK metadata policy, strict by default.
            template: Landscape (1) or portrait (2).
            artwork: Optional caller-owned Pillow image in place of the splash.
            center: Pixel focal point from the top left after EXIF orientation.
            focus: Normalized position and zoom, mutually exclusive with center.
            show_uid: Draw the player UID independently of the nickname.
            show_name: Draw the player nickname independently of the UID.
            benchmark: Include an optimizer panel. A live score sends the build
                to hsr-opt when no saved benchmark_result is given.
            benchmark_options: Optional team, main character and scoring overrides.
            benchmark_result: Matching saved result, used without rescoring.
            need_data: Include the original build and optional score if True.
                Privacy switches apply only to the image.

        Returns:
            One character image with optional build and benchmark data.

        Raises:
            CardOptionError: The metadata policy, template, crop or score is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the requested public build.
            OptimizerError: An explicitly requested live score failed.
            RenderError: The layout could not draw the build.
        """
        asset_policy = _asset_policy(asset_policy)
        options = _character_settings(
            "enka", character_id, template=template, artwork=artwork, center=center, focus=focus,
            show_uid=show_uid, show_name=show_name, benchmark=benchmark,
            benchmark_options=benchmark_options, benchmark_result=benchmark_result,
        )
        return await self._request(
            lambda: self.enka_hsr.fetch_character(uid, character_id, asset_policy=asset_policy),
            options, need_data,
        )
