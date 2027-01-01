"""Mode emblems, portrait crops and boss artwork for battle records."""

from __future__ import annotations

from hoyo.games.hsr.enums import Mode
from hoyo.games.hsr.models.endgame import (
    GameTime,
    PeakPeriod,
    RecordPeriod,
    StageAvatar,
)
from PIL import Image, ImageChops, ImageOps

from ....assets_manager import ASSETS, ArtSource, Artwork
from ....fonts import current_language
from ....i18n import date_text, tr
from ...art import (
    BLUE,
    ELEMENTS,
    GOLD,
    IVORY,
    MUTED,
    NAVY,
    RARITIES,
    TILE_INK,
    chamfer,
    clipped_mask,
    fade,
    open_image,
    palette,
    trim_alpha,
)
from ...calendar_modes import MODES
from ...typography import (
    ProfileCanvas,
    clean_text,
    fit_two_lines,
    measure,
    wrap,
)
from ...utils import RESAMPLE, coords, mix, px, ramp

STYLES = {
    Mode.MOC: MODES["ChallengeTypeChasm"],
    Mode.PURE_FICTION: MODES["ChallengeTypeStory"],
    Mode.SHADOW: MODES["ChallengeTypeBoss"],
    Mode.ANOMALY: MODES["ChallengeTypePeak"],
}
WIDTH = 960
HEADER = 190
MARGIN = 26
PANEL = WIDTH - MARGIN * 2
SLOT_GAP = 8
SLOT_WIDTH = 150
ROSTER_X = PANEL - 4 * (SLOT_WIDTH + SLOT_GAP) + SLOT_GAP
BOSS_HEIGHT = 124


def emblem(
    c: ProfileCanvas, path: ArtSource, accent: tuple[int, ...], *, tinted: bool = True
) -> None:
    """Draw the circular mode or division emblem.

    Args:
        c: Battle canvas.
        path: Packaged icon or prepared image bytes.
        accent: Color for the surround and optional tint.
        tinted: Whether to tint the emblem itself.
    """
    x, y = 85, 76
    for r in (52, 59):
        c.disc(x, y, r, (*NAVY, 160), (*accent, 141), 1.2)
    for angle in (8, 188):
        c.draw.arc(
            coords((x - 59, y - 59, x + 59, y + 59)), angle, angle + 61, GOLD, px(2)
        )
    for sign in (-1, 1):
        c.diamond(x + sign * 52, y, 4, GOLD)
    c.sprite(path, x, y, 78, tint=accent if tinted else None)


def server_date(t: GameTime, *, year: bool = False) -> str:
    """Format a challenge timestamp in the original server time.

    Args:
        t: Server-local timestamp from the SDK.
        year: Whether the label includes the year.

    Returns:
        A localized date and 24-hour time.
    """
    return f"{date_text(t, year=year)}   {t.hour:02}:{t.minute:02}"


def cycles(count: int) -> str:
    """Format a cycle count including zero.

    Args:
        count: Number of cycles reported for the encounter.

    Returns:
        Localized text for the reported count.
    """
    return tr("{count} cycle" if count == 1 else "{count} cycles", count=count)


def mode_title(c: ProfileCanvas, name: str, limit: int) -> None:
    """Draw a localized battle heading.

    Args:
        c: Battle canvas.
        name: English mode key in the locale catalog.
        limit: Maximum title width in design pixels.
    """
    # Leave air above CJK glyphs and Vietnamese diacritics in the taller Noto face.
    c.text(
        164,
        77,
        tr(name),
        62 if current_language() == "en" else 51,
        IVORY,
        face="title",
        shadow=True,
        stroke=0.5,
        limit=limit,
    )


def period_header(
    c: ProfileCanvas,
    mode: Mode,
    selected: PeakPeriod | RecordPeriod | None,
    tag: str,
    uid: str | int | None,
    height: int,
    *,
    nickname: str = "",
) -> None:
    """Draw the common period header and card border.

    Args:
        c: Battle canvas.
        mode: Endgame mode identifier.
        selected: Matching period, if the response supplied one.
        tag: Schedule label or Anomaly version.
        uid: Player identifier to display.
        height: Full card height in design pixels.
        nickname: Optional player name supplied by Anomaly.
    """
    style = STYLES[mode]
    chamfer(c, (10, 10, WIDTH - 10, height - 10), (*GOLD, 111), cut=15)
    emblem(c, ASSETS / "modes" / f"{style.icon}.png", style.accent)
    # Anomaly includes a player name in the top row and wider totals below it.
    anomaly = mode == Mode.ANOMALY
    title_limit = 457 if anomaly else 495
    heading = tr(tag).upper() if tag in {"Current", "Previous"} else tag
    c.label(
        167,
        34,
        f"{tr('HONKAI: STAR RAIL')}   /   {heading}",
        19,
        GOLD,
        face="bold",
        shadow=True,
        limit=383 if anomaly else 486,
        min_size=14,
    )
    mode_title(c, style.name, title_limit)
    if selected and selected.name:
        c.label(
            167,
            123,
            clean_text(selected.name),
            29,
            style.accent,
            face="bold",
            shadow=True,
            limit=min(480, title_limit),
            min_size=19,
        )
    right: float = WIDTH - MARGIN - 12
    if uid is not None:
        right -= c.label(
            right,
            35,
            f"UID {uid}",
            22,
            IVORY,
            face="bold",
            anchor="r",
            shadow=True,
            limit=240,
            min_size=17,
        )
    if nickname:
        if uid is not None:
            c.diamond(right - 14, 35, 3.5, MUTED)
            right -= 28
        c.label(
            right,
            35,
            clean_text(nickname),
            22,
            GOLD,
            face="bold",
            anchor="r",
            limit=min(174, right - 561),
            min_size=16,
            shadow=True,
        )

    c.rect((MARGIN, 147, WIDTH - MARGIN, 185), (*NAVY, 208))
    if selected:
        start, end = (
            server_date(selected.begin_time, year=True),
            server_date(selected.end_time, year=True),
        )
        x: float = MARGIN + 13
        x += c.label(x, 166, start, 22, MUTED, face="bold", limit=281, min_size=17) + 16
        c.line((x, 166, x + 31, 166), GOLD, 2)
        c.polygon([(x + 22, 161), (x + 33, 166), (x + 22, 171)], GOLD)
        c.label(x + 48, 166, end, 22, MUTED, face="bold", limit=281, min_size=17)
    c.label(
        WIDTH - MARGIN - 13,
        166,
        tr("Server time")
        if selected
        else tr("Previous period" if tag == "Previous" else "Current period"),
        21,
        MUTED,
        face="bold",
        anchor="r",
        limit=242 if selected else PANEL - 26,
        min_size=16,
    )


def battle_star(
    c: ProfileCanvas, x: float, y: float, side: float, *, earned: bool = True
) -> None:
    """Place an earned or empty star.

    Args:
        c: Destination canvas.
        x: Horizontal center in design pixels.
        y: Vertical center in design pixels.
        side: Icon size in design pixels.
        earned: Whether this slot counts as earned.
    """
    name = "b_star_earned.png" if earned else "b_star_base.png"
    c.sprite(ASSETS / "extra" / name, x, y, side, opacity=1 if earned else 0.24)


def extra_star(c: ProfileCanvas, x: float, y: float, side: int) -> None:
    """Draw the separate Starward star.

    Args:
        c: Destination canvas.
        x: Horizontal center in design pixels.
        y: Vertical center in design pixels.
        side: Icon size in design pixels.
    """
    path = ASSETS / "extra/extra_star.png"
    if path.is_file():
        c.sprite(path, x, y, side)
    else:
        c.label(x, y, "+1", side * 0.6, (188, 183, 255), anchor="m", face="bold")


def portrait_crop(
    image: Image.Image, width: int, height: int, avatar_id: int
) -> Image.Image:
    """Crop a character portrait while keeping the face visible.

    Args:
        image: Source RGBA artwork.
        width: Panel width in design pixels.
        height: Panel height in design pixels.
        avatar_id: Character ID used to select the crop.

    Returns:
        A cropped RGBA image with a gradient along the bottom.
    """
    # Native portraits with tall headwear need a lower crop to keep eyes above the labels.
    center = {1506: 0.90, 1415: 0.72, 1407: 0.70, 1306: 0.68}.get(avatar_id, 0.55)
    crop = ImageOps.fit(
        image, coords((width, height)), RESAMPLE, centering=(0.5, center)
    )
    crop.putalpha(
        ImageChops.multiply(
            crop.getchannel("A"), ramp(crop.size, [(0, 255), (0.75, 255), (1, 145)])
        )
    )
    return crop


def avatar(
    board: ProfileCanvas, x: int, y: int, height: int, member: StageAvatar, art: Artwork
) -> None:
    """Paint one battle team slot.

    Args:
        board: Team panel canvas.
        x: Left position in design pixels.
        y: Top position in design pixels.
        height: Panel height in design pixels.
        member: Reported level, portrait, element and Eidolon data.
        art: Prepared artwork keyed by URL.
    """
    element = str((member.model_extra or {}).get("element") or "").title()
    pair = ELEMENTS.get("Thunder" if element == "Lightning" else element)
    accent = pair[1] if pair else BLUE
    rank_color = (
        RARITIES.get(member.rarity, MUTED) if member.rarity is not None else MUTED
    )
    portrait = open_image(art.get(member.icon))
    swatch = palette(portrait)[0] if portrait else accent
    tint = mix(swatch, accent, 0.62)
    image = Image.new("RGB", coords((SLOT_WIDTH, height)), mix(NAVY, tint, 0.65))
    fade(image, mix(TILE_INK, swatch, 0.27), [(0, 235), (0.78, 14), (1, 0)])
    tile = ProfileCanvas(image)
    tile.polygon([(0, 0), (SLOT_WIDTH * 0.52, 0), (0, height)], (*accent, 46))
    if portrait:
        face = portrait_crop(portrait, SLOT_WIDTH, height, member.id)
        image.paste(face, (0, 0), face.getchannel("A"))
    else:
        tile.label(
            SLOT_WIDTH / 2,
            height / 2,
            f"#{member.id}",
            25,
            IVORY,
            face="bold",
            anchor="m",
            limit=SLOT_WIDTH - 18,
            min_size=16,
        )
    fade(image, NAVY, [(0, 0), (0.65, 0), (0.84, 128), (1, 242)])
    if pair:
        tile.disc(18, 18, 16, (*NAVY, 222), (*accent, 170))
        tile.sprite(ASSETS / "elements" / f"{pair[0]}.png", 18, 18, 23, tint=accent)
    if member.level is not None:
        tile.label(
            9,
            height - 17,
            tr("Lv. {level}", level=member.level),
            21,
            IVORY,
            face="bold",
            shadow=True,
            limit=SLOT_WIDTH - 60,
            min_size=15,
        )
    if member.rank is not None:
        tile.polygon(
            [
                (SLOT_WIDTH - 49, height),
                (SLOT_WIDTH - 38, height - 31),
                (SLOT_WIDTH, height - 31),
                (SLOT_WIDTH, height),
            ],
            (*NAVY, 229),
        )
        tile.label(
            SLOT_WIDTH - 20,
            height - 16,
            f"E{member.rank}",
            22,
            rank_color,
            face="bold",
            anchor="m",
            limit=34,
            min_size=16,
        )
    tile.rect((0, height - 3, SLOT_WIDTH, height), rank_color)
    board.im.paste(image, coords((x, y)), clipped_mask(image.size, 6))
    chamfer(
        board, (x, y, x + SLOT_WIDTH - 0.5, y + height - 0.5), (*accent, 154), cut=6
    )


def boss_lineup(
    c: ProfileCanvas, y: int, entries: list[tuple[int, dict]], art: Artwork
) -> None:
    """Paint the Shadow bosses for the selected period.

    Args:
        c: Battle canvas.
        y: Top position in design pixels.
        entries: One-based node numbers paired with boss metadata.
        art: Prepared artwork keyed by URL.
    """
    width = (PANEL - SLOT_GAP * (len(entries) - 1)) // len(entries)
    accent = STYLES[Mode.SHADOW].accent
    for i, (number, boss) in enumerate(entries):
        x = MARGIN + i * (width + SLOT_GAP)
        height = BOSS_HEIGHT - 10
        portrait = open_image(art.get(boss.get("icon") or ""))
        tone = palette(portrait)[0] if portrait else accent
        panel = Image.new("RGB", coords((width, height)), mix(TILE_INK, tone, 0.16))
        fade(
            panel,
            mix(tone, accent, 0.4),
            [(0, 181), (0.52, 0), (1, 0)],
            horizontal=True,
        )
        tile = ProfileCanvas(panel)
        if portrait:
            image = ImageOps.fit(trim_alpha(portrait), coords((115, height)), RESAMPLE)
            mask = ramp(image.size, [(0, 255), (0.62, 255), (1, 0)], horizontal=True)
            panel.paste(image, (0, 0), ImageChops.multiply(mask, image.getchannel("A")))
        else:
            tile.spark(51, height / 2, 25, accent)
        tile.label(
            107,
            22,
            tr("Node {number}", number=number),
            20,
            accent,
            face="bold",
            limit=width - 115,
            min_size=15,
        )
        name = clean_text(
            boss.get("name_mi18n") or boss.get("name") or f"#{boss.get('id', '')}"
        )
        space = width - 115
        # Keep compact unspaced names together. The three-node layout can
        # still fit three lines for longer translated boss descriptions.
        if " " not in name and measure(name, 17, "bold") <= space:
            size: float = next(
                n for n in range(22, 16, -1) if measure(name, n, "bold") <= space
            )
            lines = [name]
        else:
            lines, size = fit_two_lines(name, space, 22, 17, "bold")
            if "".join(lines).replace(" ", "") != name.replace(" ", ""):
                lines = wrap(name, space, size, "bold", 3)
        for index, line in enumerate(lines):
            tile.label(
                107,
                68 + (index - (len(lines) - 1) / 2) * (size + 2),
                line,
                size,
                IVORY,
                face="bold",
            )
        c.im.paste(panel, coords((x, y)), clipped_mask(panel.size, 8))
        chamfer(c, (x, y, x + width - 0.5, y + height - 0.5), (*accent, 137), cut=8)
