# ruff: noqa: N999  # Keep the established battle mode filename.
"""Pure Fiction period card."""

from hoyo.games.hsr.enums import Mode
from hoyo.games.hsr.models.endgame import EndgameRecord
from PIL import Image

from ....assets_manager import Artwork
from ._scheduled import render_period


def render(
    data: EndgameRecord, artwork: Artwork, *, uid: int | str, run_index: int = 0
) -> Image.Image:
    """Draw a Pure Fiction record for the selected schedule.

    Args:
        data: The SDK's Pure Fiction record.
        artwork: Prepared image bytes keyed by URL.
        uid: Target UID absent from the record.
        run_index: Must be zero for scheduled modes.

    Returns:
        An RGB card showing the selected period.

    Raises:
        CardOptionError: The record belongs to another mode or a run was specified.
    """
    return render_period(
        data, artwork, uid=uid, mode=Mode.PURE_FICTION, run_index=run_index
    )
