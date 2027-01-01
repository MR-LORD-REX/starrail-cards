"""Bind a typed SDK response to its artwork selector and pure Pillow layout."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import TypeAlias, TypeVar

from hoyo import Mode
from hoyo.games.hsr.models.calendar import Banners, EndgameSchedules, Events
from hoyo.games.hsr.models.characters import (
    EnkaCharacter,
    OwnedCharacter,
    OwnedCharacters,
)
from hoyo.games.hsr.models.endgame import AnomalyRecords, CurrencyWars, EndgameRecord
from hoyo.games.hsr.models.notes import Notes
from hoyo.games.hsr.models.profile import EnkaProfile, Info
from hoyo.games.hsr.models.progress import AchievementProgress, ExplorationProgress
from hsr_opt.models.available_lightcones import CatalogLightCone
from PIL import Image, ImageDraw

from ..assets_manager import Artwork
from ..errors import CardError, CardOptionError, RenderError
from ..fonts import font_language, text_font
from ..models.options import (
    BannerOptions,
    BattleOptions,
    CardOptions,
    CharacterOptions,
    ExplorationOptions,
    ProfileOptions,
    ScheduleOptions,
)
from .banners import utils as banner_art
from .banners.template1 import banners
from .character import utils as character_art
from .character.template1 import enka_char as enka_landscape
from .character.template1 import hoyo_char as owner_landscape
from .character.template2 import enka_char as enka_portrait
from .character.template2 import hoyo_char as owner_portrait
from .endgame_battle import utils as battle_art
from .endgame_battle.template1 import AS, CW, MOC, PF, anomaly
from .endgame_schedule import utils as schedule_art
from .endgame_schedule.template1 import end_sched
from .events import utils as event_art
from .events.template1 import events
from .personal import utils as personal_art
from .personal.template1 import achievements, exploration, notes
from .profile import utils as profile_art
from .profile.template1 import enka_profile, hoyo_profile, info

CardData: TypeAlias = (
    EnkaCharacter | OwnedCharacter | EnkaProfile | OwnedCharacters | Info
    | Banners | Events | EndgameSchedules | EndgameRecord | AnomalyRecords
    | CurrencyWars | Notes | AchievementProgress | ExplorationProgress
)
RenderOptions: TypeAlias = CardOptions | CharacterOptions
_OptionsT = TypeVar("_OptionsT", bound=RenderOptions)
_SCHEDULED = {Mode.MOC: MOC.render, Mode.PURE_FICTION: PF.render, Mode.SHADOW: AS.render}


@dataclass(frozen=True)
class _Layout:
    groups: Callable[[], list[tuple[str, ...]]]
    draw: Callable[[Artwork], Image.Image]


def _options(options: RenderOptions | None, expected: type[_OptionsT]) -> _OptionsT:
    if options is None or type(options) is CardOptions:
        return expected()
    if type(options) is not expected:
        raise CardOptionError(f"This card requires {expected.__name__}.")
    return options


def _layout(
    data: CardData,
    options: RenderOptions | None,
    cone: CatalogLightCone | None = None,
) -> _Layout:
    if isinstance(data, (EnkaCharacter, OwnedCharacter)):
        build = _options(options, CharacterOptions)
        if build.benchmark:
            if build.benchmark_result is None:
                raise CardOptionError("Offline benchmarking requires benchmark_result.")
            character_art.check_score(data, build.benchmark_result)
        if isinstance(data, EnkaCharacter):
            enka = enka_landscape if build.template == 1 else enka_portrait
            paint = partial(enka.render, data, options=build, cone=cone)
        else:
            owner = owner_landscape if build.template == 1 else owner_portrait
            paint = partial(owner.render, data, options=build, cone=cone)
        return _Layout(
            partial(character_art.artwork_groups, data, options=build, score=build.benchmark_result),
            paint,
        )
    if isinstance(data, OwnedCharacters):
        start = _options(options, ProfileOptions).start
        return _Layout(
            partial(profile_art.artwork_groups, data, start=start),
            partial(hoyo_profile.render, data, start=start),
        )
    if isinstance(data, Banners):
        now = _options(options, BannerOptions).now
        return _Layout(partial(banner_art.artwork_groups, data), partial(banners.render, data, now=now))
    if isinstance(data, (Events, EndgameSchedules)):
        personal = _options(options, ScheduleOptions).personal
        if isinstance(data, Events):
            return _Layout(
                partial(event_art.artwork_groups, data), partial(events.render, data, personal=personal)
            )
        return _Layout(
            partial(schedule_art.artwork_groups, data), partial(end_sched.render, data, personal=personal)
        )
    if isinstance(data, (EndgameRecord, AnomalyRecords, CurrencyWars)):
        if not isinstance(options, BattleOptions):
            raise CardOptionError("Battle records require BattleOptions(uid=...).")
        if isinstance(data, EndgameRecord):
            if data.mode not in _SCHEDULED:
                raise CardOptionError("Unsupported scheduled battle mode.")
            paint = partial(_SCHEDULED[data.mode], data, uid=options.uid, run_index=options.run_index)
        elif isinstance(data, AnomalyRecords):
            paint = partial(anomaly.render, data, uid=options.uid, run_index=options.run_index)
        else:
            paint = partial(CW.render, data, uid=options.uid, run_index=options.run_index)
        return _Layout(
            partial(battle_art.artwork_groups, data, run_index=options.run_index),
            paint,
        )
    if isinstance(data, ExplorationProgress):
        world_id = _options(options, ExplorationOptions).world_id
        return _Layout(
            partial(personal_art.artwork_groups, data, world_id=world_id),
            partial(exploration.render, data, world_id=world_id),
        )
    _options(options, CardOptions)
    if isinstance(data, EnkaProfile):
        return _Layout(partial(profile_art.artwork_groups, data), partial(enka_profile.render, data))
    if isinstance(data, Info):
        return _Layout(partial(profile_art.artwork_groups, data), partial(info.render, data))
    if isinstance(data, Notes):
        return _Layout(partial(personal_art.artwork_groups, data), partial(notes.render, data))
    if isinstance(data, AchievementProgress):
        return _Layout(partial(personal_art.artwork_groups, data), partial(achievements.render, data))
    raise CardOptionError("Unsupported SDK response for card rendering.")


def _watermark(image: Image.Image) -> Image.Image:
    # The last 20 pixels include the decorative rule on framed layouts. Break
    # the rule at the signature and leave the localized footer above it intact.
    if image.mode != "RGB":
        image = image.convert("RGB")
    size = 18 if image.width >= 1600 else 15
    font = text_font(size, "bold", original=True)
    text = "starrail-cards"
    draw = ImageDraw.Draw(image, "RGBA")
    right = image.width - 38
    bottom = image.height - 5
    left, top, _, _ = draw.textbbox((right, bottom), text, font=font, anchor="rb")
    draw.rounded_rectangle((left - 6, top - 2, right + 6, bottom + 2), 3, (15, 18, 34, 216))
    draw.text((right, bottom), text, fill=(240, 227, 195), font=font, anchor="rb")
    return image


def _draw(layout: _Layout, data: CardData, artwork: Artwork) -> Image.Image:
    with font_language(data.meta.language):
        try:
            return _watermark(layout.draw(artwork))
        except CardError:
            raise
        except ValueError as exc:
            raise CardOptionError(str(exc)) from exc
        except (OSError, IndexError, KeyError, TypeError, AttributeError, ArithmeticError) as exc:
            raise RenderError(f"Could not draw {type(data).__name__}.") from exc


def render(
    data: CardData,
    artwork: Artwork | None = None,
    *,
    options: RenderOptions | None = None,
) -> Image.Image:
    """Render an SDK response offline without opening network or cache clients.

    Args:
        data: A single build, profile, roster, calendar, battle or progress response.
        artwork: Prepared public image bytes by exact URL. Missing images use
            the template's visual fallbacks.
        options: Settings for this response. Battle cards require BattleOptions
            with the target UID. Scored builds require a saved benchmark_result.

    Returns:
        A caller-owned, watermarked RGB Pillow image in the response language.

    Raises:
        CardOptionError: The response, settings or selection are incompatible.
        RenderError: The selected layout could not be drawn.
    """
    return _draw(_layout(data, options), data, artwork if artwork is not None else {})
