"""One chronological Event Warp sheet, drawn entirely from prepared artwork."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from itertools import zip_longest

from hoyo.games.hsr.models.calendar import Banners
from PIL import Image, ImageChops, ImageOps

from ....assets_manager import ASSETS, Artwork
from ....fonts import current_language
from ....i18n import date_text, duration_text, localized, tr
from ...art import (
    BLUE,
    ELEMENTS,
    GOLD,
    IVORY,
    MUTED,
    NAVY,
    RARITIES,
    TILE_INK,
    background,
    chamfer,
    clipped_mask,
    fade,
    open_image,
    palette,
    trim_alpha,
)
from ...calendar import utc
from ...typography import ProfileCanvas, clean_text, fit_two_lines, measure
from ...utils import RESAMPLE, Color, coords, mix, ramp
from ..utils import PATHS, Featured, Schedule, Window, normalize

WIDTH = 960
MARGIN = 26
GUTTER = 10
COLUMN = (WIDTH - 2 * MARGIN - GUTTER) // 2
HEADER = 160
FOOTER = 44
GAP = 12
DATE_HEIGHT = 50
SHARED_HEIGHT = 48
MINT = (149, 239, 205)
LILAC = RARITIES[4]


@dataclass(frozen=True)
class Row:
    """One line of the two-column warp layout."""

    left: Featured | None
    right: Featured | None

    @property
    def height(self) -> int:
        """Use the taller tile when either item has a five-star rarity."""
        return 140 if any(i and i.rarity >= 5 for i in (self.left, self.right)) else 94


@dataclass(frozen=True)
class Section:
    """A dated warp window or a shared four-star section."""

    window: Window | None  # None is the four-star lineup common to every period.
    rows: tuple[Row, ...]

    @property
    def height(self) -> int:
        """Return the combined height of the heading and its rows."""
        header = DATE_HEIGHT if self.window else SHARED_HEIGHT
        return header + sum(row.height for row in self.rows)


def _headings(schedule: Schedule) -> tuple[str, ...]:
    headings = []
    if any(w.characters for w in schedule.windows):
        headings.append(tr("Character Warp"))
    if any(w.light_cones for w in schedule.windows):
        headings.append(tr("Light Cone Warp"))
    return tuple(headings)


def _sections(schedule: Schedule) -> list[Section]:
    """Keep partial repeats with their dates. Never infer a signature pairing."""
    windows = schedule.windows
    single_kind = len(_headings(schedule)) == 1
    shared: set[tuple[str, int]] = set()
    if len(windows) > 1:
        shared = set.intersection(
            *(
                {i.key for i in (*w.characters, *w.light_cones) if i.rarity == 4}
                for w in windows
            )
        )
        # A dates-only band would lose the association with its items.
        if any(
            not any(i.key not in shared for i in (*w.characters, *w.light_cones))
            for w in windows
        ):
            shared.clear()

    def rows(w: Window, common: bool) -> tuple[Row, ...]:
        def column(items: tuple[Featured, ...]) -> list[Featured]:
            return sorted(
                (i for i in items if (i.key in shared) == common),
                key=lambda i: -i.rarity,
            )

        left, right = column(w.characters), column(w.light_cones)
        if single_kind:
            items = left or right
            left, right = items[::2], items[1::2]
        return tuple(Row(a, b) for a, b in zip_longest(left, right))

    result = [Section(w, rows(w, False)) for w in windows]
    if shared:
        result.append(Section(None, rows(windows[0], True)))
    return result


def _countdown(window: Window, now: datetime) -> tuple[str, Color]:
    if window.ends_at <= now:
        return tr("Ended"), MUTED
    live = window.starts_at <= now
    target = window.ends_at if live else window.starts_at
    duration = duration_text((target - now).total_seconds())
    if live:
        return tr("Ends in {duration}", duration=duration), MINT
    return tr("Starts in {duration}", duration=duration), GOLD


def _ticket(c: ProfileCanvas) -> None:
    # An angled, perforated pass with a cutout star and a separate stub.
    paper = Image.new("RGBA", coords((86, 52)))
    stamp = ProfileCanvas(paper)
    stamp.polygon(
        [(0, 6), (6, 0), (80, 0), (86, 6), (86, 46), (80, 52), (6, 52), (0, 46)], GOLD
    )
    stamp.polygon(
        [(0, 32), (51, 0), (76, 0), (16, 52), (6, 52), (0, 46)], (255, 239, 200)
    )
    chamfer(stamp, (4, 4, 82, 48), NAVY, cut=4, thickness=1.5)
    for x in (0, 86):
        stamp.disc(x, 26, 7, (0, 0, 0, 0))
    for y in range(7, 48, 7):
        stamp.line((62, y, 62, y + 3), NAVY, 2)
    for x in (69, 73, 76):
        stamp.line((x, 14, x, 38), NAVY, 2 if x == 69 else 1)
    stamp.spark(33, 26, 19, NAVY, 1.15)
    stamp.diamond(33, 26, 5, GOLD)
    stamp.spark(48, 13, 5, NAVY)
    c.put(paper.rotate(17, Image.Resampling.BICUBIC, expand=True), 82, 62)
    c.spark(44, 32, 7, IVORY)
    c.spark(124, 88, 5, GOLD)


def _masthead(
    c: ProfileCanvas,
    version: str,
    height: int,
    now: datetime,
    headings: tuple[str, ...],
) -> None:
    chamfer(c, (10, 10, WIDTH - 10, height - 10), (*GOLD, 100), cut=15)
    _ticket(c)
    label = tr("HONKAI: STAR RAIL")
    if version:
        label += "   /   " + tr("VERSION {version}", version=version)
    c.label(
        148,
        29,
        label,
        19,
        GOLD,
        face="bold",
        shadow=True,
        limit=WIDTH - 180,
        min_size=15,
    )
    c.text(
        145,
        71,
        tr("Warp Schedule"),
        65 if current_language() == "en" else 54,
        IVORY,
        face="title",
        shadow=True,
        stroke=0.5,
        limit=WIDTH - 180,
    )
    c.rect((MARGIN, 115, WIDTH - MARGIN, HEADER), (*NAVY, 208))
    for index, name in enumerate(headings):
        center = (
            WIDTH / 2
            if len(headings) == 1
            else MARGIN + COLUMN / 2 + index * (COLUMN + GUTTER)
        )
        span = (
            c.label(
                center,
                137,
                name,
                28,
                GOLD,
                face="bold",
                anchor="m",
                limit=COLUMN - 80,
                min_size=17,
            )
            / 2
        )
        for side in (-1, 1):
            x = center + side * (span + 21)
            c.line((x, 137, center + side * (COLUMN / 2 - 12), 137), (*GOLD, 105))
            c.diamond(x, 137, 3.5, GOLD)
    y = height - 26
    stamp = tr("As of {date} UTC", date=f"{date_text(now)}   {now:%H:%M}")
    span = c.label(WIDTH / 2, y, stamp, 20, MUTED, face="bold", anchor="m") / 2
    for side in (-1, 1):
        x = WIDTH / 2 + side * (span + 22)
        c.spark(x, y, 6, GOLD)
        c.line(
            (x + 12 * side, y, WIDTH / 2 + side * (WIDTH / 2 - MARGIN), y), (*BLUE, 110)
        )


def _date_strip(
    c: ProfileCanvas, y: int, w: Window, now: datetime, show_version: bool
) -> None:
    right = WIDTH - MARGIN
    center = y + DATE_HEIGHT / 2
    caption, color = _countdown(w, now)
    strip = Image.new("RGB", coords((right - MARGIN, DATE_HEIGHT)), (207, 192, 167))
    fade(strip, (254, 239, 208), [(0, 250), (0.65, 60), (1, 0)], horizontal=True)
    c.im.paste(strip, coords((MARGIN, y)), clipped_mask(strip.size, 6))
    c.polygon(
        [(666, y), (right, y), (right, y + DATE_HEIGHT), (640, y + DATE_HEIGHT)],
        mix(NAVY, color, 0.14),
    )
    c.line((659, y, 633, y + DATE_HEIGHT), NAVY, 2)
    c.line((666, y, right, y), (*color, 180))
    x: float = MARGIN + 18
    date_size, time_size = 25, 23
    if show_version and w.version:
        c.label(x, center, f"v{w.version}", 22, NAVY, face="bold", limit=61)
        x += 72
        date_size, time_size = 22, 21
    dates = [(date_text(t), t.strftime("%H:%M")) for t in (w.starts_at, w.ends_at)]
    # Reserve the arrow, spacers and UTC before sizing both dates together.
    available = 624 - x - 48 - 2 * (11 + 15) - measure("UTC", 20, "bold")
    while (
        sum(
            measure(date, date_size, "bold") + measure(time, time_size, "bold")
            for date, time in dates
        )
        > available
        and date_size > 14
    ):
        date_size -= 1
        time_size = min(time_size, date_size)
    for i, (date, time) in enumerate(dates):
        if i:
            c.line((x + 1, center, x + 31, center), NAVY, 2)
            c.polygon(
                [(x + 20, center - 6), (x + 32, center), (x + 20, center + 6)], NAVY
            )
            x += 48
        x += c.label(x, center, date, date_size, NAVY, face="bold") + 11
        x += c.label(x, center, time, time_size, (61, 61, 74), face="bold") + 15
    c.label(x, center, "UTC", 20, (61, 61, 74), face="bold")
    c.disc(692, center, 11, None, color, 2)
    c.line((692, center - 7, 692, center), color, 2)
    c.line((692, center, 698, center + 3), color, 2)
    c.text(717, center, caption, 25, color, face="bold", limit=204)


def _shared_strip(c: ProfileCanvas, y: int) -> None:
    center = y + SHARED_HEIGHT / 2
    c.rect((MARGIN, y, WIDTH - MARGIN, y + SHARED_HEIGHT), (53, 41, 76))
    c.line((MARGIN, y, WIDTH - MARGIN, y), (*LILAC, 155))
    span = (
        c.label(
            WIDTH / 2 + 53,
            center,
            tr("Shared across all periods"),
            25,
            LILAC,
            face="bold",
            anchor="m",
            limit=670,
            min_size=18,
        )
        / 2
        + 53
    )
    for i in range(4):
        c.spark(WIDTH / 2 - span + 11 + i * 22, center, 10, LILAC)
    for side in (-1, 1):
        x = WIDTH / 2 + side * (span + 25)
        c.diamond(x, center, 3.5, LILAC)
        c.line(
            (x, center, WIDTH / 2 + side * (WIDTH / 2 - MARGIN - 20), center),
            (*LILAC, 90),
        )


def _element(item: Featured) -> tuple[str, Color] | None:
    key = "Thunder" if item.element == "lightning" else item.element.title()
    return ELEMENTS.get(key)


def _artwork(
    item: Featured, artwork: Artwork, height: int, text_x: int
) -> ProfileCanvas:
    image = open_image(
        next((artwork[url] for url in item.urls if url in artwork), None)
    )
    rarity = RARITIES.get(item.rarity, MUTED)
    element = _element(item)
    primary, secondary = palette(image) if image else (BLUE, NAVY)
    accent = mix(primary, element[1] if element else rarity, 0.48)
    art = Image.new("RGB", coords((COLUMN, height)), mix(TILE_INK, secondary, 0.10))
    fade(art, mix(TILE_INK, primary, 0.23), [(0, 255), (1, 0)])
    fade(art, accent, [(0, 138), (0.2, 83), (0.45, 0), (1, 0)], horizontal=True)
    tile = ProfileCanvas(art)
    # Slanted facets echo the status tab and the angle of the native cone icons.
    for offset, alpha in ((0, 42), (14, 22)):
        x = text_x + 6 + offset
        tile.polygon(
            [(x, 0), (x + 10, 0), (x - 60, height), (x - 70, height)], (*accent, alpha)
        )
    if item.path in PATHS:
        symbol = ASSETS / "paths" / (PATHS[item.path][0] + ".webp")
        if symbol.is_file():
            tile.sprite(
                symbol, COLUMN - 28, height / 2, height * 1.1, tint=IVORY, opacity=0.045
            )
    cx, cy = text_x / 2, height / 2
    if image is None:
        tile.disc(cx, cy, cy * 0.67, None, (*rarity, 128))
        tile.spark(cx, cy, cy * 0.37, rarity)
    elif item.kind == "character" and image.height > image.width * 1.1:
        # HoYoLAB figures have a transparent lower body. Keep the face near mid-row.
        crop = ImageOps.fit(
            image, coords((text_x + 16, height)), RESAMPLE, centering=(0.5, 0.22)
        )
        mask = ramp(
            crop.size, [(0, 255), (0.68, 255), (0.91, 50), (1, 0)], horizontal=True
        )
        art.paste(crop, (0, 0), ImageChops.multiply(mask, crop.getchannel("A")))
    else:
        for radius in (cy * 0.81, cy * 0.93):
            tile.disc(cx, cy, radius, None, (*rarity, 69))
        side = min(text_x - 10, height - 6)
        tile.put(
            ImageOps.contain(trim_alpha(image), coords((side, side)), RESAMPLE), cx, cy
        )
    tile.line((0, height - 1, COLUMN, height - 1), (*accent, 130))
    return tile


def _classifiers(tile: ProfileCanvas, item: Featured, x: float, y: float) -> None:
    path = PATHS.get(item.path)
    element = _element(item)
    labels = []
    if element:
        key, color = element
        labels.append((tr(key.title()), ASSETS / "elements" / f"{key}.png", color))
    if path:
        key, name = path
        labels.append((tr(name), ASSETS / "paths" / f"{key}.webp", MUTED))
    size = 22
    available = COLUMN - x - 9
    while (
        size > 13
        and sum(32 + measure(name, size, "bold") for name, _, _ in labels)
        + 16 * (len(labels) - 1)
        > available
    ):
        size -= 1
    for name, icon, color in labels:
        if icon.is_file():
            tile.sprite(icon, x + 12, y, 25, tint=color)
            x += 32
        x += tile.label(x, y, name, size, color, face="bold") + 16


def _item(
    c: ProfileCanvas,
    item: Featured,
    artwork: Artwork,
    x: int,
    y: int,
    height: int,
    shared: bool,
) -> None:
    compact = height == 94
    text_x = 112 if compact else 148
    if item.kind == "light-cone":
        text_x -= 10
    tile = _artwork(item, artwork, height, text_x)
    color = RARITIES.get(item.rarity, MUTED)
    if not shared:
        if compact:
            tile.rect((0, height - 22, text_x - 8, height), (*NAVY, 200))
        for i in range(item.rarity):
            if compact:
                tile.spark(13 + i * 17, height - 11, 7, color)
            else:
                tile.sprite(
                    ASSETS / "extra" / "star.png",
                    text_x + 10 + i * 22,
                    24,
                    31,
                    tint=color,
                )

    name = clean_text(item.name)
    if not name:
        name = (
            tr("Character #{id}", id=item.id)
            if item.kind == "character"
            else tr("Light Cone #{id}", id=item.id)
        )
    limit = COLUMN - text_x - 12
    size, minimum = (27.0, 24) if compact else (33.0, 27)
    while size > minimum and measure(name, size, "bold") > limit:
        size -= 1
    if measure(name, size, "bold") > limit:
        lines, size = fit_two_lines(
            name, limit, 25 if compact else 29, 19 if compact else 22, "bold"
        )
    else:
        lines = [name]
    center = 32 if compact else 66
    if not (_element(item) or item.path in PATHS):
        center += 14
    spacing = size
    if len(lines) > 1 and current_language() in {"th", "vi"}:
        # Leave room above and below accent marks inside the fixed-height tile.
        size -= 2
        spacing += 3
    for index, line in enumerate(lines):
        ty = center + (index - (len(lines) - 1) / 2) * spacing
        tile.label(text_x, ty, line, size, IVORY, face="bold", shadow=True)
    _classifiers(tile, item, text_x, 73 if compact else 111)
    c.im.paste(tile.im, coords((x, y)), clipped_mask(tile.im.size, 5))


@localized
def render(
    data: Banners, artwork: Artwork, *, now: datetime | None = None
) -> Image.Image:
    """Draw a localized chronological warp sheet using prepared images.

    Args:
        data: Typed HoYoLAB warp schedule.
        artwork: Preloaded portrait and icon images keyed by URL.
        now: Aware reference time, defaulting to the schedule's server clock.

    Returns:
        One RGB image with height determined by the visible pools.

    Raises:
        ValueError: The schedule is empty or a time or interval is invalid.
    """
    schedule = normalize(data)
    clock = utc(now) if now is not None else schedule.server_time
    groups = _sections(schedule)
    height = (
        HEADER
        + sum(section.height for section in groups)
        + GAP * (len(groups) - 1)
        + FOOTER
    )
    c = background(WIDTH, height)
    versions = {w.version for w in schedule.windows}
    headings = _headings(schedule)
    _masthead(
        c, next(iter(versions)) if len(versions) == 1 else "", height, clock, headings
    )
    y = HEADER
    for section in groups:
        if section.window:
            _date_strip(c, y, section.window, clock, len(versions) > 1)
            y += DATE_HEIGHT
        else:
            _shared_strip(c, y)
            y += SHARED_HEIGHT
        for row in section.rows:
            for x, item in ((MARGIN, row.left), (MARGIN + COLUMN + GUTTER, row.right)):
                if len(headings) == 1 and not row.right:
                    if item is None:
                        continue
                    x = (WIDTH - COLUMN) // 2
                if item:
                    _item(c, item, artwork, x, y, row.height, section.window is None)
                else:
                    c.line(
                        (
                            x + COLUMN / 2 - 12,
                            y + row.height / 2,
                            x + COLUMN / 2 + 12,
                            y + row.height / 2,
                        ),
                        (*MUTED, 100),
                        2,
                    )
            y += row.height
        y += GAP
    return c.im.resize((WIDTH, height), RESAMPLE)
