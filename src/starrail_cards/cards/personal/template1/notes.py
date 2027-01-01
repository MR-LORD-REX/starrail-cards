"""Real-time notes, measured from HoYoLAB's observation of the account."""

from __future__ import annotations

from datetime import UTC

from hoyo.games.hsr.models.notes import Notes
from PIL import Image, ImageOps

from ....assets_manager import ASSETS, Artwork
from ....i18n import date_text, duration_text, localized, tr
from ...art import BLUE, GOLD, IVORY, MUTED, NAVY, open_image, trim_alpha
from ...typography import ProfileCanvas, measure
from ...utils import RESAMPLE, Color, coords, px
from .._art import (
    HEADER,
    ICE,
    LILAC,
    MARGIN,
    MINT,
    PANEL,
    WIDTH,
    check,
    count,
    finish,
    frame,
    meter,
    panel,
    paste,
)


def _power_status(notes: Notes, reserved: bool) -> tuple[str, bool, str]:
    """Prefer the reported recovery duration. Never age a saved observation."""
    full = (
        notes.reserve_full
        if reserved
        else (notes.max_stamina > 0 and notes.stamina >= notes.max_stamina)
    )
    if full or reserved:
        return tr("Full" if full else "Not full"), full, ""
    seconds = notes.stamina_recovery.total_seconds()
    if seconds <= 0 and notes.stamina_full_at is not None:
        start, end = notes.observed_at, notes.stamina_full_at
        if start.utcoffset() is not None and end.utcoffset() is not None:
            seconds = (end - start).total_seconds()
    if seconds <= 0:
        return tr("Not full"), False, ""
    duration = duration_text(seconds, precise=True)
    return tr("Full in {duration}", duration=duration), False, duration


def _orb(c: ProfileCanvas, notes: Notes, reserved: bool, accent: Color) -> None:
    x, y = 78, 106
    c.disc(x, y, 54, (*NAVY, 182), (*accent, 92), 4)
    c.disc(x, y, 46, (*accent, 39), (*accent, 94))
    if not reserved and notes.max_stamina > 0 and notes.stamina > 0:
        ratio = min(1, notes.stamina / notes.max_stamina)
        c.draw.arc(
            coords((x - 54, y - 54, x + 54, y + 54)),
            -90,
            -90 + 360 * ratio,
            accent,
            px(4),
        )
    c.diamond(x - 54, y, 5, IVORY)
    c.diamond(x + 54, y, 5, IVORY)
    source = open_image(ASSETS / "extra" / "TP.png")
    if source:
        image = ImageOps.contain(trim_alpha(source), coords((76, 76)), RESAMPLE)
        if reserved:
            # The reserved orb has a cyan tint and no numerical cap in Notes.
            tint = ImageOps.colorize(
                ImageOps.grayscale(image), "#0a458e", "#fbffff", "#48c9df", midpoint=158
            )
            tint.putalpha(image.getchannel("A"))
            image = tint
        c.put(image, x, y)
    else:
        c.spark(x, y, 34, accent)
        c.spark(x, y, 19, IVORY)


def _power(notes: Notes, reserved: bool) -> ProfileCanvas:
    accent = (131, 230, 244) if reserved else LILAC
    tile = panel((PANEL - 12) // 2, 180, accent, 57)
    label = "Reserved Trailblaze Power" if reserved else "Trailblaze Power"
    tile.label(23, 27, tr(label), 28, IVORY, face="bold", limit=368, min_size=16)
    _orb(tile, notes, reserved, accent)
    if reserved:
        tile.text(157, 89, f"{notes.reserved_stamina:,}", 56, IVORY, limit=234)
    else:
        count(tile, 157, 89, notes.stamina, notes.max_stamina, 56, limit=234)
    status, full, duration = _power_status(notes, reserved)
    if full:
        check(tile, 169, 139, MINT)
    else:
        tile.disc(169, 139, 10, None, accent, 2)
        if duration:
            tile.line((169, 133, 169, 139), accent, 2)
            tile.line((169, 139, 174, 142), accent, 2)
        else:
            tile.line((164, 139, 174, 139), accent, 2)
    lines, size = [status], 26
    if duration and measure(status, 18, "bold") > 211:
        # Keep each number with its unit, even when the locale uses spaces.
        before, _, after = status.partition(duration)
        lines = (
            [before.strip(), duration + after] if before else [duration, after.strip()]
        )
        size = 19
    for i, line in enumerate(lines):
        tile.label(
            190,
            139 + (i - (len(lines) - 1) / 2) * 23,
            line,
            size,
            MINT if full else accent,
            face="bold",
            limit=211,
            min_size=16,
        )
    return tile


def _counters(notes: Notes) -> list[tuple[str, int, int]]:
    """Echo of War is a remaining allowance. The weekly modes can share points."""
    values = [
        ("Daily Training", notes.training_score, notes.max_training_score),
        ("Echo of War", notes.echo_of_war_remaining, notes.echo_of_war_limit),
    ]
    if notes.period_max_score > 0 or notes.period_score:
        values.append(
            ("Accumulated Points", notes.period_score, notes.period_max_score)
        )
    elif notes.max_universe_score > 0 or notes.universe_score:
        values.append(
            ("Simulated Universe", notes.universe_score, notes.max_universe_score)
        )
    return values


@localized
def render(data: Notes, artwork: Artwork) -> Image.Image:
    """Draw the reported stamina, recovery, daily and weekly counters.

    Args:
        data: Owner notes, including the timestamp of the observation.
        artwork: Prepared public images. This template uses only package art.

    Returns:
        An RGB card showing the state at the time of observation.
    """
    notes = data
    top = HEADER + 192
    height = top + 183
    c = frame(height, "notes", "Real-Time Notes")
    paste(c, _power(notes, False), MARGIN, HEADER)
    paste(c, _power(notes, True), WIDTH // 2 + 6, HEADER)

    stats = panel(PANEL, 121, BLUE, 28)
    values = _counters(notes)
    span = PANEL / len(values)
    for i, (name, current, total) in enumerate(values):
        x = i * span
        if i:
            stats.line((x, 18, x, 103), (*MUTED, 65))
        stats.label(
            x + 22, 26, tr(name), 25, MUTED, face="bold", limit=span - 42, min_size=15
        )
        color = (GOLD, ICE, LILAC)[i]
        start, space = x + 22, span - 45
        if name == "Echo of War":
            # Keep the ratio highlighted whether the language puts “left” first or last.
            before, _, after = tr("{count} left").partition("{count}")
            word = (before or after).strip()
            label_width = min(span / 2 - 14, measure(word, 24, "bold"))
            space -= label_width + 13
            if before:
                start += label_width + 13
        end = count(stats, start, 67, current, total, 42, color=color, limit=space)
        if name == "Echo of War":
            stats.label(
                x + 22 if before else end + 13,
                73,
                word,
                24,
                MUTED,
                face="bold",
                limit=label_width,
                min_size=15,
            )
        meter(stats, x + 23, 101, x + span - 23, current, total, color)
    paste(c, stats, MARGIN, top)
    observed = notes.observed_at
    if observed.utcoffset() is not None:
        observed = observed.astimezone(UTC)
        label = tr(
            "As of {date}   {time} UTC",
            date=date_text(observed.date()),
            time=observed.strftime("%H:%M"),
        )
        length = c.label(
            WIDTH / 2,
            height - 34,
            label,
            22,
            MUTED,
            face="bold",
            anchor="m",
            limit=PANEL - 80,
            min_size=17,
        )
        for sign in (-1, 1):
            x = WIDTH / 2 + sign * (length / 2 + 18)
            c.spark(x, height - 34, 6, GOLD)
            c.line(
                (x + sign * 14, height - 34, WIDTH / 2 + sign * PANEL / 2, height - 34),
                (*BLUE, 102),
            )
    return finish(c, height)
