"""One HoYoLAB Trailblazer overview for public and owner fetch_info results."""

from __future__ import annotations

from importlib.resources.abc import Traversable

from hoyo.games.hsr.enums import Schedule
from hoyo.games.hsr.models.profile import EndgameSummary, Info, Section
from PIL import Image, ImageOps

from ....assets_manager import ASSETS, ArtSource, Artwork
from ....i18n import localized, tr
from ...art import (
    BLUE,
    GOLD,
    IVORY,
    MUTED,
    NAVY,
    TILE_INK,
    background,
    chamfer,
    clipped_mask,
    fade,
    open_image,
    trim_alpha,
)
from ...calendar_modes import MODES, Mode
from ...typography import ProfileCanvas, clean_text, fit_two_lines
from ...utils import RESAMPLE, SCALE, Color, coords, mix, px
from ..utils import ProfileArtwork, _resolve_artwork
from ._layout import (
    MARGIN,
    TILE_WIDTH,
    WIDTH,
    Metric,
    _draw_frame,
    _draw_masthead,
    _metric_icon,
)

PANEL = WIDTH - 2 * MARGIN
ROW = 94
GAP = 10
SUMMARY = 162
PURPLE = (216, 182, 255)
STAR = ASSETS / "extra/b_star_earned.png"
EXTRA = ASSETS / "extra/extra_star.png"
BOSS = ASSETS / "extra/boss_star.png"


def _extra_text(value: object) -> str:
    return clean_text(value) if isinstance(value, str) else ""


def _overview_metrics(info: Info) -> list[Metric]:
    stats = info.overview
    stickers = (stats.model_extra or {}).get("dream_paster_num")
    if isinstance(stickers, str) and stickers.isdecimal():
        stickers = int(stickers)
    values = (
        ("Active days", stats.active_days, "days"),
        ("Characters", stats.characters, "characters"),
        ("Achievements", stats.achievements, "achievements"),
        ("Chests", stats.chests, "chests"),
        ("Dream stickers", stickers, "stickers"),
        ("Pets", stats.pets, "pets"),
    )
    return [
        Metric(tr(label), f"{count:,}", icon)
        for label, count, icon in values
        if type(count) is int
    ]


def _rule(c: ProfileCanvas, y: float, title: str = "") -> None:
    length = 0.0
    if title:
        length = c.label(
            WIDTH / 2,
            y,
            title,
            23,
            GOLD,
            face="bold",
            anchor="m",
            limit=PANEL - 100,
            min_size=18,
            shadow=True,
        )
    for sign in (-1, 1):
        x = WIDTH / 2 + sign * (length / 2 + 18)
        c.line((x, y, WIDTH / 2 + sign * PANEL / 2, y), (*BLUE, 135))
        c.diamond(x, y, 3, GOLD)
    if not title:
        c.spark(WIDTH / 2, y, 7, GOLD)


def _overview(c: ProfileCanvas, metrics: list[Metric], y: int) -> None:
    # Give an incomplete row the whole width when HoYoLAB omits a counter.
    split = (len(metrics) + 1) // 2
    c.rect((MARGIN, y, WIDTH - MARGIN, y + 132), (29, 41, 64, 205), 8, (*BLUE, 95))
    c.line((MARGIN + 18, y + 66, WIDTH - MARGIN - 18, y + 66), (*BLUE, 80))
    for i, row in enumerate((metrics[:split], metrics[split:])):
        middle = y + 33 + i * 66
        width = PANEL / len(row)
        for j, metric in enumerate(row):
            x = MARGIN + j * width
            if j:
                c.line((x, middle - 19, x, middle + 19), (*BLUE, 85))
            c.disc(x + 43, middle, 21, (*NAVY, 208), (*GOLD, 105))
            _metric_icon(c, metric.icon, x + 43, middle)
            c.label(
                x + 79,
                middle - 11,
                metric.value,
                30,
                IVORY,
                face="bold",
                limit=width - 87,
            )
            c.label(
                x + 79,
                middle + 15,
                metric.label,
                20,
                MUTED,
                limit=width - 87,
                min_size=14,
            )


def _heading(c: ProfileCanvas, info: Info, y: int) -> None:
    schedules = {
        section.data.schedule
        for section in (info.moc, info.pure_fiction, info.shadow)
        if section.data and section.status in ("available", "not_played")
    }
    period = ""
    if len(schedules) == 1:
        period = (
            "Previous period" if Schedule.PREVIOUS in schedules else "Current period"
        )
    right: float = WIDTH - MARGIN
    if period:
        right -= (
            c.label(
                right,
                y,
                tr(period),
                21,
                GOLD,
                face="bold",
                anchor="r",
                limit=280,
                min_size=16,
            )
            + 16
        )
    length = c.label(
        MARGIN,
        y,
        tr("Challenge records"),
        31,
        IVORY,
        face="bold",
        limit=right - MARGIN - 32,
        min_size=20,
    )
    c.line((MARGIN + length + 18, y, right, y), (*BLUE, 145))
    c.diamond(right, y, 3, GOLD)


def _state(section: Section) -> str:
    if section.status == "failed":
        return tr("Could not load")
    if section.status == "not_played":
        return tr("Not played")
    if section.status == "unavailable" or section.data is None:
        return tr("Unavailable")
    return ""


def _panel(
    width: int, height: int, accent: Color, icon: ArtSource, *, native: bool = False
) -> ProfileCanvas:
    image = Image.new("RGB", coords((width, height)), TILE_INK)
    fade(image, accent, [(0, 66), (0.35, 27), (1, 11)], horizontal=True)
    fade(image, NAVY, [(0, 0), (1, 93)])
    c = ProfileCanvas(image)
    center = 52 if width == PANEL else 46
    y = ROW / 2
    c.disc(center, y, 36, (*NAVY, 150), (*accent, 136))
    c.diamond(center - 36, y, 3, accent)
    c.diamond(center + 36, y, 3, accent)
    if native and (art := open_image(icon)):
        c.put(ImageOps.contain(trim_alpha(art), coords((56, 56)), RESAMPLE), center, y)
    elif not native and not isinstance(icon, bytes) and icon.is_file():
        c.sprite(icon, center, y, 54, tint=accent)
        c.sprite(icon, width - 88, y + 18, 186, tint=accent, opacity=0.06)
    else:
        c.spark(center, y, 23, accent)
    return c


def _place(
    c: ProfileCanvas, tile: ProfileCanvas, x: int, y: int, accent: Color
) -> None:
    w, h = tile.im.size
    c.im.paste(tile.im, coords((x, y)), clipped_mask((w, h), 9))
    chamfer(c, (x, y, x + w / SCALE - 0.5, y + h / SCALE - 0.5), (*accent, 135), cut=9)
    c.line((x + 10, y, x + 94, y), mix(accent, IVORY, 0.2), 1.5)


def _score(
    c: ProfileCanvas,
    x: float,
    y: float,
    label: str,
    value: str,
    color: Color,
    icon: Traversable | None = None,
    *,
    limit: int = 96,
) -> None:
    if icon and icon.is_file():
        c.sprite(icon, x - 20, y, 32)
        c.label(
            x + 4, y, value, 31, color, face="bold", limit=limit / 2 - 4, min_size=19
        )
    else:
        c.label(
            x, y, value, 30, color, face="bold", anchor="m", limit=limit, min_size=18
        )
    c.label(x, y + 29, tr(label), 20, MUTED, anchor="m", limit=limit, min_size=13)


def _mode_title(tile: ProfileCanvas, name: str, subtitle: str, accent: Color) -> None:
    wide = tile.im.width == px(PANEL)
    left, space = (105, 303) if wide else (96, TILE_WIDTH - 110)
    lines, size = (
        fit_two_lines(subtitle, space, 22, 18, "regular") if subtitle else ([], 22)
    )
    top = (47, 31, 22)[len(lines)]
    tile.label(
        left,
        top,
        tr(name),
        29 if wide else 28,
        IVORY,
        face="bold",
        limit=space,
        min_size=16,
    )
    for i, line in enumerate(lines):
        tile.label(left, (51 if len(lines) == 2 else 65) + i * 23, line, size, accent)


def _challenge(
    c: ProfileCanvas,
    y: int,
    section: Section[EndgameSummary],
    mode: Mode,
) -> None:
    accent = mode.accent
    tile = _panel(PANEL, ROW, accent, ASSETS / "modes" / f"{mode.icon}.png")
    state, data = _state(section), section.data
    if state or data is None:
        _mode_title(tile, mode.name, "", accent)
        tile.label(
            PANEL - 30,
            47,
            state,
            24,
            MUTED,
            anchor="r",
            limit=315,
            min_size=17,
        )
    else:
        _mode_title(tile, mode.name, clean_text(data.best_floor), accent)
        for x in (428, 651):
            tile.line((x, 20, x, 74), (*accent, 85))
        _score(
            tile,
            484 if data.extra_stars else 539,
            34,
            "Stars",
            str(data.stars),
            GOLD,
            STAR,
        )
        if data.extra_stars:
            _score(tile, 595, 34, "Extra", str(data.extra_stars), PURPLE, EXTRA)
        _score(tile, 715, 34, "Battles", f"{data.battles:,}", IVORY)
    _place(c, tile, MARGIN, y, accent)


def _anomaly(c: ProfileCanvas, info: Info, y: int, mode: Mode) -> None:
    accent = mode.accent
    tile = _panel(TILE_WIDTH, SUMMARY, accent, ASSETS / "modes" / f"{mode.icon}.png")
    section = info.anomaly
    state = _state(section)
    _mode_title(tile, mode.name, "" if state else tr("Best record"), accent)
    if not state and (best := section.data):
        tile.line((16, 91, TILE_WIDTH - 16, 91), (*accent, 100))
        _score(tile, 67, 113, "Knights", str(best.mob_stars), GOLD, STAR)
        _score(tile, 191, 113, "Boss", str(best.boss_stars), (255, 166, 197), BOSS)
        _score(tile, 315, 113, "Battles", f"{best.battles:,}", IVORY)
    else:
        tile.label(
            TILE_WIDTH / 2,
            116,
            state,
            24,
            MUTED,
            anchor="m",
            limit=TILE_WIDTH - 32,
            min_size=17,
        )
    _place(c, tile, MARGIN, y, accent)


def _currency_wars(c: ProfileCanvas, info: Info, y: int, art: ProfileArtwork) -> None:
    section = info.currency_wars
    state, brief = _state(section), section.data
    if brief and section.status in ("available", "not_played"):
        if not brief.unlocked:
            state = tr("Locked")
        elif not brief.has_played:
            state = tr("Not played")
    icon = art.division if not state and art.division else ASSETS / "extra/cw_coin.png"
    tile = _panel(TILE_WIDTH, SUMMARY, PURPLE, icon, native=True)
    division = ""
    if not state and brief:
        division = _extra_text(
            (brief.division.model_extra or {}).get("name_with_num")
        ) or clean_text(brief.division.name)
        tile.line((16, 91, TILE_WIDTH - 16, 91), (*PURPLE, 100))
        _score(tile, 82, 113, "Season Lv.", str(brief.season_level), IVORY, limit=136)
        score = f"{brief.weekly_score:,} / {brief.max_weekly_score:,}"
        _score(tile, 263, 113, "Weekly score", score, GOLD, limit=206)
    else:
        tile.label(
            TILE_WIDTH / 2,
            116,
            state,
            24,
            MUTED,
            anchor="m",
            limit=TILE_WIDTH - 32,
            min_size=17,
        )
    _mode_title(tile, "Currency Wars", division, PURPLE)
    _place(c, tile, WIDTH - MARGIN - TILE_WIDTH, y, PURPLE)


@localized
def render(data: Info, artwork: Artwork) -> Image.Image:
    """Draw an account overview and the supplied challenge summaries.

    Args:
        data: Typed HoYoLAB overview including per-section availability.
        artwork: Prepared public images keyed by URL.

    Returns:
        An RGB summary preserving reported zeroes and unavailable sections.

    Raises:
        ValueError: The response provider or player UID is inconsistent.
    """
    info = data
    art = _resolve_artwork(info, artwork)
    title = _extra_text((info.overview.model_extra or {}).get("season_title"))
    overview_y = 231 if title else 199
    rows_y = overview_y + 193
    summary_y = rows_y + 3 * ROW + 2 * GAP + 40
    height = summary_y + SUMMARY + MARGIN
    c = background(WIDTH, height, art.background)
    _draw_masthead(c, info, art)
    if title:
        _rule(c, 204, title)
    _overview(c, _overview_metrics(info), overview_y)
    _heading(c, info, rows_y - 30)
    for i, (key, section) in enumerate(
        (
            ("ChallengeTypeChasm", info.moc),
            ("ChallengeTypeStory", info.pure_fiction),
            ("ChallengeTypeBoss", info.shadow),
        )
    ):
        _challenge(c, rows_y + i * (ROW + GAP), section, MODES[key])
    _rule(c, summary_y - 20)
    _anomaly(c, info, summary_y, MODES["ChallengeTypePeak"])
    _currency_wars(c, info, summary_y, art)
    _draw_frame(c, height)
    return c.im.resize((WIDTH, height), RESAMPLE)
