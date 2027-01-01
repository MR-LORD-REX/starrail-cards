"""One page of a HoYoLAB owner's character roster."""

from hoyo.games.hsr.models.characters import OwnedCharacters
from PIL import Image

from ....assets_manager import Artwork
from ....i18n import localized
from ..utils import page_for
from ._layout import _draw_profile


@localized
def render(data: OwnedCharacters, artwork: Artwork, *, start: int = 1) -> Image.Image:
    """Draw up to eight consecutive owner builds in SDK order.

    Args:
        data: Complete owner roster.
        artwork: Prepared public images keyed by URL.
        start: One-based position of the first visible character.

    Returns:
        An RGB card including the visible range and total roster count.

    Raises:
        ValueError: The provider, player UID or starting position is invalid.
    """
    return _draw_profile(page_for(data, start), artwork)
