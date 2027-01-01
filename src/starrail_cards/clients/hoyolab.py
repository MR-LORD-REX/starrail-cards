"""HoYoLAB owner, public battle and calendar card methods."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import cast

import hsr_opt
from hoyo import AssetPolicy, Hoyo, HSRClient, Language, Schedule, Server
from hoyo.core.auth import CookieInput
from hoyo.games.hsr.models.calendar import Banners, EndgameSchedules, Events
from hoyo.games.hsr.models.characters import OwnedCharacter, OwnedCharacters
from hoyo.games.hsr.models.endgame import AnomalyRecords, CurrencyWars, EndgameRecord
from hoyo.games.hsr.models.notes import Notes
from hoyo.games.hsr.models.profile import Info
from hoyo.games.hsr.models.progress import AchievementProgress, ExplorationProgress
from hsr_opt import BenchmarkResponse
from PIL import Image

from ..cache import AssetCache
from ..errors import CardOptionError
from ..models.options import (
    BannerOptions,
    BattleOptions,
    BenchmarkOptions,
    CardOptions,
    ExplorationOptions,
    Focus,
    ProfileOptions,
    ScheduleOptions,
)
from ..models.results import (
    CardResult,
    CurrencyWarsCardResult,
    ExplorationCardResult,
    ProfileCardResult,
)
from ._base import _asset_policy, _CardClient, _character_settings, _language, _settings


def _schedule(value: Schedule, *, strict: bool = False, need_all: bool = True) -> Schedule:
    if type(strict) is not bool:
        raise CardOptionError("strict must be a boolean.")
    if type(need_all) is not bool:
        raise CardOptionError("need_all must be a boolean.")
    try:
        return Schedule(value)
    except (TypeError, ValueError):
        raise CardOptionError("schedule must be CURRENT or PREVIOUS.") from None


class HoyolabCards(_CardClient[HSRClient]):
    """Generate HoYoLAB cards using a configured general account.

    Use one event loop per client. SDK errors propagate unchanged. Owner
    methods require matching private credentials on each call. A calendar
    override requires its owner's credentials and either uid or a game_uid
    declared on those credentials. Keep owner results private even when a
    card hides progress or player details.

    Attributes:
        hsr: Active HoYoLAB client. Owner methods also require private_cookies.
        lang: Language selected for the SDK.
        cache: Shared or client-local cache for public images only.
    """

    def __init__(
        self,
        hsr: HSRClient | None = None,
        *,
        cookies: CookieInput | None = None,
        game_uid: int | str | None = None,
        server: Server | str | None = None,
        env_file: str | Path | None = ".env",
        lang: Language | str | None = None,
        cache: AssetCache | None = None,
        optimizer: hsr_opt.Client | None = None,
    ) -> None:
        """Borrow an existing HSR client or create one with the SDK's configuration.

        Args:
            hsr: Optional borrowed HoYoLAB data client.
            cookies: General account credentials for a new client.
            game_uid: Default role UID for a new client.
            server: Default game server for a new client.
            env_file: SDK environment file for a new client. None disables file loading.
            lang: SDK language. Uses English or the borrowed client's language.
            cache: Optional shared image cache.
            optimizer: Optional borrowed optimizer for character benchmarks.

        Raises:
            CardOptionError: A supplied setting conflicts with a borrowed client.
            ConfigurationError: The SDK cannot configure a new general account.
        """
        if hsr is not None and (
            cookies is not None or game_uid is not None or server is not None
            or env_file not in (None, ".env")
        ):
            raise CardOptionError("Configure the borrowed HSR client directly.")
        self.lang = _language(hsr, lang)
        self.hsr = hsr if hsr is not None else Hoyo.HSR(
            cookies=cookies, game_uid=game_uid, server=server, env_file=env_file, lang=self.lang
        )
        super().__init__(self.hsr, hsr is None, cache, optimizer)

    async def profile_card(
        self, uid: int | str, *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
        asset_policy: AssetPolicy = AssetPolicy.STRICT,
        start: int = 1,
        template: int = 1,
        need_data: bool = False,
    ) -> ProfileCardResult[OwnedCharacters]:
        """Draw up to eight builds from the owner's complete character roster.

        Args:
            uid: Target owner's game UID.
            private_cookies: Matching owner credentials for this request.
            server: Optional SDK server override.
            asset_policy: SDK metadata policy, strict by default.
            start: One-based position of the first build, defaulting to 1.
            template: Roster layout number, currently 1.
            need_data: Include the complete private roster if True.

        Returns:
            One page, the full character selection and adjacent page positions.

        Raises:
            CardOptionError: The template, metadata policy or start position is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the owner's roster.
            RenderError: The layout could not draw the requested page.
        """
        options = _settings(ProfileOptions, template=template, start=start)
        asset_policy = _asset_policy(asset_policy)
        result = await self._request(
            lambda: self.hsr.fetch_characters(
                uid, private_cookies=private_cookies, server=server, asset_policy=asset_policy,
            ),
            options, need_data,
        )
        return cast(ProfileCardResult[OwnedCharacters], result)

    async def character_card(
        self, uid: int | str, character_id: int | str, *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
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
    ) -> CardResult[OwnedCharacter]:
        """Render one character build from the owner's roster.

        Args:
            uid: Target owner's game UID.
            character_id: Exact character or form ID returned by profile_card.
            private_cookies: Matching owner credentials for this request.
            server: Optional SDK server override.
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
            HoyoError: The SDK could not obtain the requested owner build.
            OptimizerError: An explicitly requested live score failed.
            RenderError: The layout could not draw the build.
        """
        asset_policy = _asset_policy(asset_policy)
        options = _character_settings(
            "hoyolab", character_id, template=template, artwork=artwork, center=center, focus=focus,
            show_uid=show_uid, show_name=show_name, benchmark=benchmark,
            benchmark_options=benchmark_options, benchmark_result=benchmark_result,
        )
        return await self._request(
            lambda: self.hsr.fetch_character(
                uid, character_id, private_cookies=private_cookies,
                server=server, asset_policy=asset_policy,
            ),
            options, need_data,
        )

    async def info_card(
        self, uid: int | str, *,
        schedule: Schedule = Schedule.CURRENT,
        strict: bool = False,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[Info]:
        """Draw a compact account overview with challenge summaries.

        Args:
            uid: Target game UID.
            schedule: Current or previous challenge period.
            strict: Ask the SDK to raise on unavailable sections.
            private_cookies: Optional owner credentials for this request.
            server: Optional SDK server override.
            template: Overview layout number, currently 1.
            need_data: Include the original composite response if True.

        Returns:
            An overview showing the available sections and optional source data.

        Raises:
            CardOptionError: The template, schedule, strict flag or identity is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the overview or a required section.
            RenderError: The layout could not draw the overview.
        """
        options = _settings(CardOptions, template=template)
        schedule = _schedule(schedule, strict=strict)
        return await self._request(
            lambda: self.hsr.fetch_info(
                uid, schedule=schedule, strict=strict,
                private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )

    async def banners_card(
        self, *,
        private_cookies: CookieInput | None = None,
        uid: int | str | None = None,
        server: Server | str | None = None,
        now: datetime | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[Banners]:
        """Draw the warp schedule by version and exact time window.

        Args:
            private_cookies: Optional owner credentials for this request.
            uid: Optional calendar role, defaulting to the SDK account.
            server: Optional SDK server override.
            now: Timezone-aware clock override. The default is server time.
            template: Calendar layout number, currently 1.
            need_data: Include the original response, including any private progress.

        Returns:
            An image of the available character and Light Cone banners.

        Raises:
            CardOptionError: The template or timezone-aware clock override is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the warp schedule.
            RenderError: The layout could not draw the banners.
        """
        options = _settings(BannerOptions, template=template, now=now)
        return await self._request(
            lambda: self.hsr.fetch_banners(
                private_cookies=private_cookies, uid=uid, server=server,
            ),
            options, need_data,
        )

    async def events_card(
        self, *,
        private_cookies: CookieInput | None = None,
        uid: int | str | None = None,
        server: Server | str | None = None,
        personal: bool = False,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[Events]:
        """Draw current and upcoming events using the server clock.

        Args:
            private_cookies: Optional owner credentials for this request.
            uid: Optional calendar role, defaulting to the SDK account.
            server: Optional SDK server override.
            personal: Include reported account progress in the image if True.
            template: Calendar layout number, currently 1.
            need_data: Include the original response, including any private progress.

        Returns:
            An event calendar with optional reported progress.

        Raises:
            CardOptionError: The template or personal flag is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the event calendar.
            RenderError: The layout could not draw the event calendar.
        """
        options = _settings(ScheduleOptions, template=template, personal=personal)
        return await self._request(
            lambda: self.hsr.fetch_events(
                private_cookies=private_cookies, uid=uid, server=server,
            ),
            options, need_data,
        )

    async def endgame_card(
        self, *,
        private_cookies: CookieInput | None = None,
        uid: int | str | None = None,
        server: Server | str | None = None,
        personal: bool = False,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[EndgameSchedules]:
        """Draw endgame rotations and their available rewards.

        Args:
            private_cookies: Optional owner credentials for this request.
            uid: Optional calendar role, defaulting to the SDK account.
            server: Optional SDK server override.
            personal: Include reported account progress in the image if True.
            template: Calendar layout number, currently 1.
            need_data: Include the original response, including any private progress.

        Returns:
            A challenge calendar with optional personal results.

        Raises:
            CardOptionError: The template or personal flag is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the endgame calendar.
            RenderError: The layout could not draw the endgame calendar.
        """
        options = _settings(ScheduleOptions, template=template, personal=personal)
        return await self._request(
            lambda: self.hsr.fetch_endgames(
                private_cookies=private_cookies, uid=uid, server=server,
            ),
            options, need_data,
        )

    async def moc_card(
        self, uid: int | str, *,
        schedule: Schedule = Schedule.CURRENT,
        need_all: bool = True,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[EndgameRecord]:
        """Render Memory of Chaos for a target game account.

        Args:
            uid: Target game UID.
            schedule: Current or previous challenge period.
            need_all: Request all reported floors from the SDK, default True.
            private_cookies: Optional owner credentials for this request.
            server: Optional SDK server override.
            template: Battle layout number, currently 1.
            need_data: Include the complete SDK response if True.

        Returns:
            A card showing the selected period and played floors.

        Raises:
            CardOptionError: The template, schedule or need_all flag is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the Memory of Chaos record.
            RenderError: The layout could not draw the selected period.
        """
        options = _settings(BattleOptions, uid=uid, template=template)
        schedule = _schedule(schedule, need_all=need_all)
        return await self._request(
            lambda: self.hsr.fetch_moc(
                uid, schedule=schedule, need_all=need_all,
                private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )

    async def pf_card(
        self, uid: int | str, *,
        schedule: Schedule = Schedule.CURRENT,
        need_all: bool = True,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[EndgameRecord]:
        """Render Pure Fiction for a target game account.

        Args:
            uid: Target game UID.
            schedule: Current or previous challenge period.
            need_all: Request all reported floors from the SDK, default True.
            private_cookies: Optional owner credentials for this request.
            server: Optional SDK server override.
            template: Battle layout number, currently 1.
            need_data: Include the complete SDK response if True.

        Returns:
            A card showing the selected period and reported team scores.

        Raises:
            CardOptionError: The template, schedule or need_all flag is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the Pure Fiction record.
            RenderError: The layout could not draw the selected period.
        """
        options = _settings(BattleOptions, uid=uid, template=template)
        schedule = _schedule(schedule, need_all=need_all)
        return await self._request(
            lambda: self.hsr.fetch_pf(
                uid, schedule=schedule, need_all=need_all,
                private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )

    async def shadow_card(
        self, uid: int | str, *,
        schedule: Schedule = Schedule.CURRENT,
        need_all: bool = True,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[EndgameRecord]:
        """Render Apocalyptic Shadow for a target game account.

        Args:
            uid: Target game UID.
            schedule: Current or previous challenge period.
            need_all: Request all reported floors from the SDK, default True.
            private_cookies: Optional owner credentials for this request.
            server: Optional SDK server override.
            template: Battle layout number, currently 1.
            need_data: Include the complete SDK response if True.

        Returns:
            A card showing the selected period and boss encounters.

        Raises:
            CardOptionError: The template, schedule or need_all flag is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the Apocalyptic Shadow record.
            RenderError: The layout could not draw the selected period.
        """
        options = _settings(BattleOptions, uid=uid, template=template)
        schedule = _schedule(schedule, need_all=need_all)
        return await self._request(
            lambda: self.hsr.fetch_shadow(
                uid, schedule=schedule, need_all=need_all,
                private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )

    async def anomaly_card(
        self, uid: int | str, *,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[AnomalyRecords]:
        """Render Anomaly Arbitration for a target game account.

        Args:
            uid: Target game UID.
            private_cookies: Optional owner credentials for this request.
            server: Optional SDK server override.
            template: Battle layout number, currently 1.
            need_data: Include the complete SDK response if True.

        Returns:
            A card showing the first reported record and its encounter totals.

        Raises:
            CardOptionError: The template or target is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the Anomaly Arbitration record.
            RenderError: The layout could not draw the current record.
        """
        options = _settings(BattleOptions, uid=uid, template=template)
        return await self._request(
            lambda: self.hsr.fetch_anomaly(
                uid, private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )

    async def cw_card(
        self, uid: int | str, *,
        private_cookies: CookieInput | None = None,
        server: Server | str | None = None,
        run_index: int = 0,
        template: int = 1,
        need_data: bool = False,
    ) -> CurrencyWarsCardResult[CurrencyWars]:
        """Render Currency Wars for a target game account.

        Args:
            uid: Target game UID.
            private_cookies: Optional owner credentials for this request.
            server: Optional SDK server override.
            run_index: Zero-based archive position. Use zero for an empty list.
            template: Battle layout number, currently 1.
            need_data: Include the complete SDK response if True.

        Returns:
            A card with run navigation, including at position zero in an empty archive.

        Raises:
            CardOptionError: The template or archive position is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the Currency Wars archive.
            RenderError: The layout could not draw the selected run.
        """
        options = _settings(BattleOptions, uid=uid, template=template, run_index=run_index)
        result = await self._request(
            lambda: self.hsr.fetch_cw(
                uid, private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )
        return cast(CurrencyWarsCardResult[CurrencyWars], result)

    memory_of_chaos = moc_card
    pure_fiction = pf_card
    apocalyptic_shadow = shadow_card
    currency_war = cw_card

    async def notes_card(
        self, uid: int | str, *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[Notes]:
        """Render the owner’s real-time notes at their observation time.

        Args:
            uid: Target owner's game UID.
            private_cookies: Matching owner credentials for this request.
            server: Optional SDK server override.
            template: Layout number, currently 1.
            need_data: Include the complete private response if True.

        Returns:
            A card with stamina, recovery and daily and weekly counters.

        Raises:
            CardOptionError: The template is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the owner’s notes.
            RenderError: The layout could not draw the notes.
        """
        options = _settings(CardOptions, template=template)
        return await self._request(
            lambda: self.hsr.fetch_notes(
                uid, private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )

    async def achievements_card(
        self, uid: int | str, *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> CardResult[AchievementProgress]:
        """Render the owner’s medal and achievement counts.

        Args:
            uid: Target owner's game UID.
            private_cookies: Matching owner credentials for this request.
            server: Optional SDK server override.
            template: Layout number, currently 1.
            need_data: Include the complete private response if True.

        Returns:
            A card showing medal totals and reported progress by series.

        Raises:
            CardOptionError: The template is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the owner’s achievement counts.
            RenderError: The layout could not draw the achievements.
        """
        options = _settings(CardOptions, template=template)
        return await self._request(
            lambda: self.hsr.fetch_achievements(
                uid, private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )

    async def exploration_card(
        self, uid: int | str, *,
        private_cookies: CookieInput,
        server: Server | str | None = None,
        world_id: int | None = None,
        template: int = 1,
        need_data: bool = False,
    ) -> ExplorationCardResult[ExplorationProgress]:
        """Render an overview or a single world from the owner’s exploration data.

        Args:
            uid: Target owner's game UID.
            private_cookies: Matching owner credentials for this request.
            server: Optional SDK server override.
            world_id: Exact world ID returned by the overview, or None to list all worlds.
            template: Layout number, currently 1.
            need_data: Include the complete private response if True.

        Returns:
            The selected view and navigation. The overview also lists world IDs and names.

        Raises:
            CardOptionError: The template or world ID is invalid.
            ClientClosedError: The client is closing or closed.
            HoyoError: The SDK could not obtain the owner’s exploration data.
            RenderError: The layout could not draw the selected view.
        """
        options = _settings(ExplorationOptions, template=template, world_id=world_id)
        result = await self._request(
            lambda: self.hsr.fetch_exploration(
                uid, private_cookies=private_cookies, server=server,
            ),
            options, need_data,
        )
        return cast(ExplorationCardResult[ExplorationProgress], result)
