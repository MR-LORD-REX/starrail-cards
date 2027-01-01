"""Compact public Enka showcase."""

from hoyo.games.hsr.models.profile import EnkaProfile
from PIL import Image

from ....assets_manager import Artwork
from ....i18n import localized
from ._layout import _draw_profile


@localized
def render(data: EnkaProfile, artwork: Artwork) -> Image.Image:
    """Draw the player's profile and public featured characters.

    Args:
        data: Enka showcase with player statistics and featured builds.
        artwork: Prepared public images keyed by URL.

    Returns:
        A compact RGB card that preserves the showcase order.

    Raises:
        ValueError: The response provider or player UID is inconsistent.
    """
    return _draw_profile(data, artwork)
