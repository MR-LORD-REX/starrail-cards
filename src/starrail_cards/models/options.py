"""Tuning parameters for the synchronous layouts and async clients."""

from __future__ import annotations

from typing import Annotated, Self

from hsr_opt import BenchmarkResponse, ConfiguredTeammate, CustomMain
from hsr_opt.models import ScoringMode
from PIL import Image
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    WithJsonSchema,
    model_validator,
)

PillowImage = Annotated[Image.Image, WithJsonSchema({"type": "object", "title": "Pillow image"})]


class _Options(BaseModel):
    """Shared validation rules for immutable, explicitly named options."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, arbitrary_types_allowed=True,
        allow_inf_nan=False, hide_input_in_errors=True,
    )


class Focus(_Options):
    """Locate the subject of a character painting in normalized coordinates.

    Attributes:
        x: Fraction of oriented width from the left, 0 to 1. Defaults to 0.5.
        y: Fraction of oriented height from the top, 0 to 1. Defaults to 0.345.
        zoom: Positive crop magnification, defaulting to 0.78.
    """

    x: float = Field(default=0.5, ge=0, le=1, strict=True)
    y: float = Field(default=0.345, ge=0, le=1, strict=True)
    zoom: float = Field(default=0.78, gt=0, strict=True)


class BenchmarkOptions(_Options):
    """Configure a live hsr-opt benchmark.

    Attributes:
        team: Exactly three configured teammates, or None for the default team.
        custom_main: Eidolon and Light Cone overrides, or None for the original build.
        scoring_mode: Optimizer metric. Defaults to auto and accepts dps, buffer,
            heal or shield for supported character kits.
        engine_character_id: Alternate kit ID for the same character. None lets
            the optimizer select a kit from the build.
    """

    team: tuple[ConfiguredTeammate, ConfiguredTeammate, ConfiguredTeammate] | None = None
    custom_main: CustomMain | None = None
    scoring_mode: ScoringMode = "auto"
    engine_character_id: StrictStr | StrictInt | None = None


class CharacterOptions(_Options):
    """Configure a character layout from either provider.

    Attributes:
        template: Landscape (1, default) or portrait (2).
        artwork: Caller-owned Pillow image or None to use the standard splash.
            Custom artwork stays out of the image cache and serialization.
        center: Pixel coordinates from the top left after EXIF orientation.
            Defaults to the center of the visible part of custom artwork.
        focus: Optional normalized crop and zoom, mutually exclusive with center.
        show_uid: Whether to draw the player's UID, default True.
        show_name: Whether to draw the player's nickname, default True.
        benchmark: Whether to include the optimizer panel, default False.
        benchmark_options: Optional overrides for a live score.
        benchmark_result: Optional saved score for this provider and character.
            Requires benchmark=True and excludes new overrides.
    """

    template: StrictInt = Field(default=1, ge=1, le=2)
    artwork: PillowImage | None = Field(default=None, exclude=True, repr=False)
    center: tuple[StrictFloat, StrictFloat] | None = None
    focus: Focus | None = None
    show_uid: StrictBool = True
    show_name: StrictBool = True
    benchmark: StrictBool = False
    benchmark_options: BenchmarkOptions | None = None
    benchmark_result: BenchmarkResponse | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.artwork is not None and min(self.artwork.size) <= 0:
            raise ValueError("The artwork must have nonzero dimensions.")
        if self.center is not None:
            if self.artwork is None:
                raise ValueError("center requires a Pillow artwork image.")
            if self.focus is not None:
                raise ValueError("Choose either a pixel center or normalized focus.")
            if min(self.center) < 0:
                raise ValueError("The center must be inside the image.")
        if not self.benchmark and (self.benchmark_options is not None or self.benchmark_result is not None):
            raise ValueError("Benchmark options and results require benchmark=True.")
        if self.benchmark_result is not None and self.benchmark_options is not None:
            raise ValueError("A saved score cannot be combined with new overrides.")
        return self


class CardOptions(_Options):
    """Select the shared template for a non-character layout.

    Attributes:
        template: Template number, currently 1.
    """

    template: StrictInt = Field(default=1, ge=1, le=1)


class ProfileOptions(CardOptions):
    """Select a window of the HoYoLAB roster.

    Attributes:
        template: Template number, currently 1.
        start: One-based start of a window of up to eight builds. Defaults to 1.
    """

    start: StrictInt = Field(default=1, ge=1)


class BannerOptions(CardOptions):
    """Configure the clock used by the banner card.

    Attributes:
        template: Template number, currently 1.
        now: Timezone-aware instant, or None to use the server timestamp.
    """

    now: AwareDatetime | None = Field(default=None, strict=True)


class ScheduleOptions(CardOptions):
    """Choose public or personal event and endgame schedules.

    Attributes:
        template: Template number, currently 1.
        personal: Include account progress in the image. Defaults to False and
            leaves the private source data unchanged.
    """

    personal: StrictBool = False


class BattleOptions(CardOptions):
    """Identify the target of a battle record.

    Attributes:
        template: Template number, currently 1.
        uid: Target UID to display when the record omits it.
        run_index: Zero-based Currency Wars archive position, defaulting to zero.
    """

    uid: StrictInt | StrictStr
    run_index: StrictInt = Field(default=0, ge=0)


class ExplorationOptions(CardOptions):
    """Select an exploration overview or one world.

    Attributes:
        template: Template number, currently 1.
        world_id: SDK world ID, or None to list all worlds in the overview.
    """

    world_id: StrictInt | None = None
