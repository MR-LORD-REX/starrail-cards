"""Shared masthead, character tiles and metrics for compact profile cards."""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

from hoyo.games.hsr.enums import Server
from hoyo.games.hsr.models.character import Character, Player
from hoyo.games.hsr.models.profile import EnkaProfile, Info
from PIL import Image, ImageOps

from ....assets_manager import ASSETS, Artwork
from ....fonts import continues_cluster
from ....i18n import date_text, tr
from ...art import (
    BLUE,
    ELEMENTS,
    GOLD,
    IVORY,
    MUTED,
    RARITIES,
    STATIC,
    background,
    chamfer,
    clipped_mask,
    disc_image,
    open_image,
    tile_backdrop,
    trim_alpha,
)
from ...typography import ProfileCanvas, clean_text, fit_two_lines, measure, wrap
from ...utils import PATH_NAMES, RESAMPLE, Color, Point, coords, fit_size, mix, px
from ..utils import (
    CharacterArtwork,
    HoYoLABPage,
    Profile,
    ProfileArtwork,
    RosterEntry,
    _resolve_artwork,
)

WIDTH: Final = 828
MARGIN = 24
GUTTER = 14
TILE_WIDTH = (WIDTH - 2 * MARGIN - GUTTER) // 2
TILE_HEIGHT = 151
TILE_TEXT_X = 129
CONE_SIZE = (43, 64)
CONE_TEXT_X = TILE_TEXT_X + CONE_SIZE[0] + 12
CONE_TEXT_WIDTH = TILE_WIDTH - CONE_TEXT_X - 12
ROW_GAP = 10
METRIC_HEIGHT = 48
METRIC_GAP = 7

SOFT_GOLD = (208, 175, 121)
SIGNATURE_SIZE = 20
SIGNATURE_Y = 197
SIGNATURE_STEP = 23
SERVER_LABELS: dict[str, str] = {
    Server.ASIA: "Asia Server",
    Server.USA: "America Server",
    Server.EUROPE: "Europe Server",
    Server.EUROPE_ALIAS: "Europe Server",
    Server.CHINA: "China Server",
    Server.SEA: "SEA Server",
}


@dataclass(frozen=True)
class Metric:
    """One available account counter and its display label and icon."""

    label: str
    value: str
    icon: str


@dataclass(frozen=True)
class Layout:
    """Measured rows, positions and footer for one compact showcase."""

    signature: tuple[str, ...]
    metrics: tuple[Metric, ...]
    metric_y: int
    roster_y: int
    positions: tuple[tuple[int, int], ...]
    footer_y: int
    height: int


def _collection_metrics(player: Player) -> tuple[Metric, ...]:
    stats = player.stats
    values = (
        ("Achievements", stats.achievement_count, "achievements"),
        ("Owned characters", stats.character_count, "characters"),
        ("Light Cones", stats.light_cone_count, "cone"),
        ("Simulated Universe", stats.max_simulated_universe_world, "universe"),
        ("Relics", stats.relic_count, "relics"),
        ("Readable books", stats.book_count, "book"),
        ("Music tracks", stats.music_count, "music"),
        ("Friends", player.friend_count, "friends"),
    )
    return tuple(
        Metric(
            tr(label),
            tr("World {world}", world=f"{value:,}")
            if icon == "universe"
            else f"{value:,}",
            icon,
        )
        for label, value, icon in values
        if value is not None
    )


def _get_layout(profile: Profile) -> Layout:
    signature: tuple[str, ...]
    metrics: tuple[Metric, ...]
    if isinstance(profile, HoYoLABPage):
        signature = ()
        metrics = ()
        metric_y = 0
        roster_y = 199
    else:
        signature = tuple(
            wrap(
                clean_text(profile.player.signature, multiline=True),
                WIDTH - 2 * MARGIN - 22,
                SIGNATURE_SIZE,
                "regular",
                2,
            )
        )
        metric_y = 230 if signature else 190
        metrics = _collection_metrics(profile.player)
        metric_rows = (len(metrics) + 3) // 4
        roster_y = metric_y + metric_rows * (METRIC_HEIGHT + METRIC_GAP) + 18
    start = roster_y + 25
    count = len(profile.characters)
    tiles = tuple(
        (
            (WIDTH - TILE_WIDTH) // 2
            if count % 2 and i == count - 1
            else MARGIN + (i % 2) * (TILE_WIDTH + GUTTER),
            start + (i // 2) * (TILE_HEIGHT + ROW_GAP),
        )
        for i in range(count)
    )
    end = tiles[-1][1] + TILE_HEIGHT if tiles else start + 92
    footer_y = end + 16
    if isinstance(profile, HoYoLABPage):
        height = end + MARGIN
    else:
        player = profile.player
        show_footer = bool(player.personal_card_id or _birthday_label(player.birthday))
        height = footer_y + (45 if show_footer else 18)
    return Layout(signature, metrics, metric_y, roster_y, tiles, footer_y, height)


def _birthday_label(birthday: int | None) -> str | None:
    if birthday is None:
        return None
    month, day = divmod(birthday, 100)
    if 1 <= month <= 12 and 1 <= day <= monthrange(2024, month)[1]:
        return date_text(date(2024, month, day), year=False)
    return None


def _draw_frame(canvas: ProfileCanvas, height: int) -> None:
    inset = 9
    chamfer(canvas, (inset, inset, WIDTH - inset, height - inset), (*BLUE, 101), cut=14)
    for x, dx in ((inset, 1), (WIDTH - inset, -1)):
        for y, dy in ((inset, 1), (height - inset, -1)):
            points = [
                (x, y + 29 * dy),
                (x, y + 14 * dy),
                (x + 14 * dx, y),
                (x + 31 * dx, y),
            ]
            canvas.draw.line([coords(p) for p in points], (*GOLD, 194), width=px(1))


def _avatar(canvas: ProfileCanvas, x: float, y: float, path: bytes | None) -> None:
    canvas.disc(x, y, 53, (19, 30, 52), (*GOLD, 88), 1)
    canvas.disc(x, y, 49, (29, 42, 65), (*GOLD, 237), 1.4)
    if portrait := open_image(path):
        canvas.put(disc_image(portrait, 94), x, y)
    else:
        canvas.spark(x, y, 23, (*GOLD, 210))
        canvas.disc(x, y, 34, None, (*BLUE, 158), 0.8)
    for offset in (-53, 53):
        canvas.diamond(x, y + offset, 3.75, GOLD)


def _identity_chip(
    canvas: ProfileCanvas, x: float, y: float, label: str, value: int
) -> float:
    label = tr(label)
    tracking = 0.55 if label.isascii() else 0
    label_length = min(238, measure(label, 15, "bold", tracking))
    value_length = measure(str(value), 24, "bold")
    width = 36 + label_length + value_length
    canvas.rect((x, y, x + width, y + 32), (15, 24, 43, 239), 6, (*BLUE, 142))
    canvas.label(
        x + 11,
        y + 16,
        label,
        15,
        MUTED,
        face="bold",
        tracking=tracking,
        limit=label_length,
        min_size=12,
    )
    canvas.label(x + width - 11, y + 16, str(value), 24, GOLD, face="bold", anchor="r")
    return width


def _draw_masthead(
    canvas: ProfileCanvas,
    profile: Profile | Info,
    artwork: ProfileArtwork,
    signature: tuple[str, ...] = (),
) -> None:
    player = profile.player
    _avatar(canvas, 87, 96, artwork.avatar)
    heading = tr("TRAILBLAZER PROFILE")
    canvas.label(
        159,
        38,
        heading,
        15,
        GOLD,
        face="bold",
        tracking=2.25 if heading.isascii() else 0,
        limit=520,
        min_size=13,
    )
    nickname = clean_text(player.nickname or "") or tr("Trailblazer")
    canvas.label(
        153,
        79,
        nickname,
        59 if isinstance(profile, Info) else 65,
        IVORY,
        face="title",
        limit=WIDTH - 277 if isinstance(profile, EnkaProfile) else 390,
        min_size=35,
        shadow=True,
    )

    uid = f"UID {profile.uid}"
    uid_y = 124 if isinstance(profile, Info) else 117
    length = canvas.label(159, uid_y, uid, 23, IVORY, face="bold", shadow=True)
    if isinstance(profile, Info):
        server = profile.player.region_name or profile.region
    elif isinstance(profile, HoYoLABPage):
        server = profile.player.region_name or profile.player.region or ""
    else:
        server = profile.region or ""
        server = Server.__members__.get(server, server)
    # The SDK can return a server code, an English label, or a localized name.
    server = SERVER_LABELS.get(server, server)
    if server in SERVER_LABELS.values():
        server = tr(server)
    if server and (region := clean_text(server)):
        x = 159 + length + 13
        canvas.diamond(x, uid_y, 2.75, GOLD)
        canvas.label(
            x + 12,
            uid_y,
            region,
            17,
            MUTED,
            face="bold",
            tracking=0.85 if region.isascii() else 0,
            limit=WIDTH - MARGIN - x - 12,
            min_size=14,
            shadow=True,
        )

    next_x = 158.0
    chip_y = uid_y + 18
    if player.level is not None:
        next_x += (
            _identity_chip(canvas, next_x, chip_y, "TRAILBLAZE LV.", player.level) + 10
        )
    if not isinstance(profile, EnkaProfile):
        canvas.rect(
            (next_x, chip_y, next_x + 119, chip_y + 32),
            (15, 24, 43, 231),
            6,
            (*BLUE, 142),
        )
        canvas.disc(next_x + 16, chip_y + 16, 3.2, (146, 213, 255))
        canvas.label(
            next_x + 30, chip_y + 16, "HoYoLAB", 18, IVORY, face="bold", tracking=0.7
        )
        return

    _identity_chip(canvas, next_x, 135, "EQUILIBRIUM", profile.player.equilibrium_level)
    right = WIDTH - MARGIN
    canvas.rect((right - 94, 25, right, 51), (11, 20, 37, 230), 6, (*BLUE, 158))
    canvas.disc(right - 78, 38, 2.8, (147, 237, 215))
    canvas.label(
        right - 16, 38, "ENKA", 15, IVORY, anchor="r", face="bold", tracking=1.6
    )

    if signature:
        top = SIGNATURE_Y if len(signature) == 1 else SIGNATURE_Y - 8
        bottom = top + SIGNATURE_STEP * (len(signature) - 1)
        canvas.line((MARGIN + 5, top - 8, MARGIN + 5, bottom + 9), (*SOFT_GOLD, 220), 1)
        canvas.diamond(MARGIN + 5, top - 8, 2.6, GOLD)
        for index, line in enumerate(signature):
            canvas.label(
                MARGIN + 18,
                top + index * SIGNATURE_STEP,
                line,
                SIGNATURE_SIZE,
                IVORY,
                shadow=True,
            )


def _metric_icon(canvas: ProfileCanvas, name: str, x: float, y: float) -> None:
    paths = {
        "achievements": STATIC / "img" / "achievements.png",
        "universe": STATIC / "img" / "su.png",
        "characters": ASSETS / "icons" / "teams.png",
        "relics": ASSETS / "icons" / "relics.png",
    }
    if name in paths and paths[name].is_file():
        canvas.sprite(
            paths[name], x, y, 26 if name == "achievements" else 23, tint=GOLD
        )
        return

    def line(points: list[Point], thick: float = 1.55) -> None:
        canvas.draw.line(
            [coords((x + dx, y + dy)) for dx, dy in points], GOLD, width=px(thick)
        )

    if name == "days":
        canvas.draw.rounded_rectangle(
            coords((x - 10, y - 9, x + 10, y + 10)), px(2), outline=GOLD, width=px(1.5)
        )
        line([(-10, -4), (10, -4)])
        for dx in (-5, 5):
            line([(dx, -12), (dx, -7)], 2)
        canvas.spark(x, y + 3, 5, GOLD)
    elif name == "chests":
        line([(-11, 9), (-11, -4), (-7, -9), (7, -9), (11, -4), (11, 9), (-11, 9)])
        line([(-11, -1), (11, -1)])
        for dx in (-7, 7):
            line([(dx, -8), (dx, 9)])
        canvas.diamond(x, y, 3.5, GOLD)
    elif name == "stickers":
        line([(-10, -10), (10, -10), (10, 2), (2, 10), (-10, 10), (-10, -10)])
        line([(2, 10), (2, 2), (10, 2)])
        canvas.spark(x - 2, y - 2, 5, GOLD)
    elif name == "pets":
        for dx, dy in ((-9, -3), (-3, -8), (3, -8), (9, -3)):
            canvas.disc(x + dx, y + dy, 2.7, GOLD)
        for dx, dy in ((-4, 6), (4, 6), (0, 3)):
            canvas.disc(x + dx, y + dy, 4.8, GOLD)
    elif name == "cone":
        line([(-9, -9), (2, -12), (10, 7), (-2, 11), (-9, -9)])
        line([(-7, -10), (-12, -4), (-6, 12), (0, 11)])
        canvas.spark(x + 1, y - 1, 4, GOLD)
    elif name == "book":
        line(
            [
                (-11, -8),
                (-6, -9),
                (0, -6),
                (6, -9),
                (11, -8),
                (11, 8),
                (6, 7),
                (0, 10),
                (-6, 7),
                (-11, 8),
                (-11, -8),
            ]
        )
        line([(0, -6), (0, 10)])
    elif name == "music":
        line([(-7, 6), (-7, -8), (9, -12), (9, 3)])
        line([(-7, -3), (9, -7)])
        canvas.disc(x - 10, y + 7, 3.75, GOLD)
        canvas.disc(x + 6, y + 4, 3.75, GOLD)
    elif name == "friends":
        canvas.disc(x - 4, y - 6, 4.2, None, GOLD, 1.5)
        canvas.disc(x + 7, y - 4, 2.8, None, GOLD, 1.45)
        canvas.draw.arc(coords((x - 12, y, x + 3, y + 15)), 180, 360, GOLD, px(1.5))
        canvas.draw.arc(
            coords((x + 2, y + 1, x + 13, y + 13)), 205, 360, GOLD, px(1.45)
        )
    else:
        canvas.spark(x, y, 10, GOLD)


def _section_rule(canvas: ProfileCanvas, y: float) -> None:
    canvas.line((MARGIN, y, WIDTH - MARGIN, y), (*BLUE, 122), 0.75)
    canvas.diamond(MARGIN, y, 2.45, GOLD)
    canvas.diamond(WIDTH - MARGIN, y, 2.45, GOLD)


def _metrics(canvas: ProfileCanvas, layout: Layout) -> None:
    gap = 8
    width = (WIDTH - MARGIN * 2 - gap * 3) / 4
    for i, metric in enumerate(layout.metrics):
        x = MARGIN + i % 4 * (width + gap)
        y = layout.metric_y + i // 4 * (METRIC_HEIGHT + METRIC_GAP)
        canvas.rect(
            (x, y, x + width, y + METRIC_HEIGHT), (29, 41, 64, 238), 7, (*BLUE, 105)
        )
        canvas.disc(x + 23, y + 24, 16.25, (14, 22, 40), (*GOLD, 80), 0.9)
        _metric_icon(canvas, metric.icon, x + 23, y + 24)
        canvas.label(
            x + 47,
            y + 15.5,
            metric.value,
            24,
            IVORY,
            face="bold",
            limit=width - 55,
            min_size=19,
        )
        canvas.label(
            x + 47,
            y + 35.5,
            metric.label,
            16,
            MUTED,
            limit=width - 55,
            min_size=11,
        )


def _stars(
    canvas: ProfileCanvas, x: float, y: float, count: int, size: float, color: Color
) -> None:
    for i in range(count):
        canvas.spark(x + i * size * 2.65, y, size, color)


def _element(char: RosterEntry) -> tuple[str, Color] | None:
    """Match the SDK element even when a provider uses the Lightning alias."""
    key = "Thunder" if char.element == "Lightning" else char.element
    return ELEMENTS.get(key) if key else None


def _classifiers(canvas: ProfileCanvas, char: RosterEntry, y: float) -> None:
    def abbreviation(key: str, color: Color) -> None:
        text = tr(key).upper()
        end = 2
        while end < len(text) and continues_cluster(text, end):
            end += 1
        canvas.label(right, y, text[:end], 12, color, face="bold", anchor="m")

    right = TILE_WIDTH - 22
    if element := _element(char):
        file_name, color = element
        if (path := ASSETS / "elements" / (file_name + ".png")).is_file():
            canvas.sprite(path, right, y, 25, tint=color)
        else:
            abbreviation(file_name.title(), color)
        right -= 29
    if char.path and (name := PATH_NAMES.get(char.path)):
        if (path := ASSETS / "paths" / (str(char.path).lower() + ".webp")).is_file():
            canvas.sprite(path, right, y, 25, tint=IVORY)
        else:
            abbreviation(name, IVORY)


def _rank(canvas: ProfileCanvas, x: float, y: float, label: str, color: Color) -> None:
    canvas.rect((x, y - 10, x + 30, y + 10), (12, 17, 32, 180), 4, (*color, 97))
    canvas.label(x + 15, y, label, 16, color, face="bold", anchor="m")


def _cone_title(title: str) -> tuple[list[str], float]:
    """Keep short CJK names on one line and allow long translations a third."""
    size = fit_size(title, 20, CONE_TEXT_WIDTH)
    if size >= 18 and measure(title, size, "bold") <= CONE_TEXT_WIDTH:
        return [title], size
    lines, size = fit_two_lines(title, CONE_TEXT_WIDTH, 20, 16, "bold")
    if lines[-1].endswith("…") and not title.endswith("…"):
        return wrap(title, CONE_TEXT_WIDTH, 15, "bold", 3), 15
    return lines, size


def _cone(canvas: ProfileCanvas, char: RosterEntry, artwork: CharacterArtwork) -> None:
    x = TILE_TEXT_X
    canvas.line((x, 73.5, TILE_WIDTH - 13, 73.5), (*BLUE, 109), 0.8)
    cone = char.light_cone
    if cone is None:
        _metric_icon(canvas, "cone", x + 23, 112)
        canvas.label(
            CONE_TEXT_X,
            112,
            tr("No Light Cone"),
            19,
            MUTED,
            limit=CONE_TEXT_WIDTH,
            min_size=14,
        )
        return

    color = RARITIES.get(cone.rarity, MUTED) if cone.rarity else MUTED
    width, height = CONE_SIZE
    top = 112 - height / 2
    canvas.rect(
        (x, top - 1.5, x + width + 3, top + height + 1.5),
        (16, 23, 40),
        4,
        (*color, 229),
    )
    if art := open_image(artwork.light_cone):
        art = trim_alpha(art)
        if art.width >= art.height * 0.9:
            # The HoYoLAB fallback is a square item icon, including its own frame.
            thumb = ImageOps.contain(art, coords(CONE_SIZE), method=RESAMPLE)
            canvas.put(thumb, x + 1.5 + width / 2, 112)
        else:
            thumb = ImageOps.fit(art, coords(CONE_SIZE), method=RESAMPLE)
            canvas.im.paste(thumb, coords((x + 1.5, top)), thumb.getchannel("A"))
    else:
        _metric_icon(canvas, "cone", x + 23, 112)

    title = clean_text(cone.name or "") or tr("Light Cone")
    level = tr("Lv. {level}", level=cone.level)
    title_x = CONE_TEXT_X
    lines, title_size = _cone_title(title)
    step, level_y = (16, 136) if len(lines) == 3 else (18, 131)
    for i, line in enumerate(lines):
        canvas.label(
            title_x,
            102 + (i - (len(lines) - 1) / 2) * step,
            line,
            title_size,
            IVORY,
            face="bold",
        )
    level_width = canvas.label(
        title_x,
        level_y,
        level,
        17,
        MUTED,
        face="bold",
        limit=82,
        min_size=13,
    )
    if cone.rarity is not None:
        _stars(canvas, title_x + level_width + 12, level_y, cone.rarity, 4.1, color)
    if isinstance(char, Character) and char.light_cone is not None:
        _rank(
            canvas, TILE_WIDTH - 43, level_y, f"S{char.light_cone.superimpose}", color
        )


def _character_tile(
    board: ProfileCanvas,
    char: RosterEntry,
    artwork: CharacterArtwork,
    x: int,
    y: int,
) -> None:
    element = _element(char)
    figure = open_image(artwork.figure)
    splash = open_image(artwork.splash) if figure is None else None
    tile, accent = tile_backdrop(
        TILE_WIDTH,
        TILE_HEIGHT,
        char.id,
        element[1] if element else BLUE,
        splash,
        open_image(artwork.portrait) if not (splash or figure) else None,
        figure,
    )
    name = clean_text(char.name or "") or tr("Character #{id}", id=char.id)
    name_width = TILE_WIDTH - TILE_TEXT_X - 12
    level_y = 55.5
    if measure(name, 21, "bold") > name_width:
        lines, size = fit_two_lines(name, name_width, 21, 18, "bold")
        for index, line in enumerate(lines):
            tile.label(TILE_TEXT_X, 14 + index * 20, line, size, IVORY, face="bold")
        level_y = 58.5
    else:
        tile.label(
            TILE_TEXT_X, 25, name, 29, IVORY, face="bold", limit=name_width, min_size=21
        )

    level = tr("Lv. {level}", level=char.level)
    chip_width = 17 + min(60, measure(level, 18, "bold"))
    tile.rect(
        (TILE_TEXT_X, level_y - 10.5, TILE_TEXT_X + chip_width, level_y + 10.5),
        (14, 23, 42, 242),
        4,
        (*accent, 183),
    )
    tile.label(
        TILE_TEXT_X + 8.5,
        level_y,
        level,
        18,
        IVORY,
        face="bold",
        limit=60,
        min_size=13,
    )
    if char.rarity is not None:
        _stars(
            tile,
            TILE_TEXT_X + chip_width + 12,
            level_y,
            char.rarity,
            4.25,
            RARITIES.get(char.rarity, IVORY),
        )
    if isinstance(char, Character):
        _rank(tile, TILE_WIDTH - 108, level_y, f"E{char.eidolons_unlocked}", GOLD)
    _classifiers(tile, char, level_y)
    _cone(tile, char, artwork)

    board.im.paste(tile.im, coords((x, y)), clipped_mask(tile.im.size, 9))
    chamfer(
        board,
        (x, y, x + TILE_WIDTH - 0.5, y + TILE_HEIGHT - 0.5),
        (*accent, 203),
        cut=9,
    )
    board.line((x + 10, y, x + 95, y), (*mix(accent, IVORY, 0.23), 250), 1.3)


def _roster(
    canvas: ProfileCanvas, layout: Layout, profile: Profile, artwork: ProfileArtwork
) -> None:
    y = layout.roster_y
    count = len(profile.characters)
    right = WIDTH - MARGIN
    if isinstance(profile, HoYoLABPage):
        status = f"{profile.start}–{profile.end} / {profile.total}" if count else "0"
        width = measure(status, 20, "bold") + 28
        length = canvas.label(
            MARGIN,
            y,
            tr("Owned characters"),
            30,
            IVORY,
            face="bold",
            limit=right - MARGIN - width - 48,
            min_size=20,
        )
        canvas.line((MARGIN + length + 19, y, right - width - 18, y), (*BLUE, 136))
        canvas.diamond(right - width - 18, y, 3, GOLD)
        canvas.rect(
            (right - width, y - 14, right, y + 14), (24, 36, 59), 6, (*BLUE, 157)
        )
        canvas.label(right - width / 2, y, status, 20, GOLD, face="bold", anchor="m")
        empty_message = "No characters in this roster"
    else:
        canvas.label(
            MARGIN,
            y,
            tr("Featured characters"),
            30,
            IVORY,
            face="bold",
            limit=right - MARGIN - 80,
            min_size=20,
        )
        status = f"{count} / 8" if count <= 8 else str(count)
        canvas.rect((right - 63, y - 12, right, y + 12), (28, 37, 56), 5, (*BLUE, 125))
        canvas.label(right - 31.5, y, status, 17, GOLD, face="bold", anchor="m")
        empty_message = "No public featured characters"

    if not count:
        top = y + 25
        canvas.rect(
            (MARGIN, top, right, layout.footer_y - 16),
            (22, 32, 52),
            8,
            (*BLUE, 99),
        )
        center = (top + layout.footer_y - 16) / 2
        canvas.spark(WIDTH / 2, center - 15, 9, GOLD)
        canvas.label(
            WIDTH / 2,
            center + 14,
            tr(empty_message),
            21,
            MUTED,
            anchor="m",
            limit=WIDTH - 2 * MARGIN - 20,
            min_size=17,
        )
        return

    characters: Sequence[RosterEntry] = profile.characters
    for char, (x, top) in zip(characters, layout.positions, strict=True):
        _character_tile(canvas, char, artwork.characters[char.id], x, top)


def _footer(canvas: ProfileCanvas, profile: EnkaProfile, y: int) -> None:
    birthday = _birthday_label(profile.player.birthday)
    card = profile.player.personal_card_id
    if not (birthday or card):
        return
    _section_rule(canvas, y)
    canvas.spark(WIDTH / 2, y, 5.25, GOLD)
    if birthday:
        canvas.label(MARGIN, y + 18, tr("Birthday {date}", date=birthday), 15.5, MUTED)
    if card:
        canvas.label(
            WIDTH - MARGIN,
            y + 18,
            tr("Profile card #{card}", card=card),
            15.5,
            MUTED,
            anchor="r",
        )


def _draw_profile(profile: Profile, images: Artwork) -> Image.Image:
    """Share the tile grid and masthead between the two profile providers."""
    artwork = _resolve_artwork(profile, images)
    layout = _get_layout(profile)
    canvas = background(WIDTH, layout.height, artwork.background)
    _draw_masthead(canvas, profile, artwork, layout.signature)
    _metrics(canvas, layout)
    _roster(canvas, layout, profile, artwork)
    if isinstance(profile, EnkaProfile):
        _footer(canvas, profile, layout.footer_y)
    _draw_frame(canvas, layout.height)
    return canvas.im.resize((WIDTH, layout.height), RESAMPLE)
