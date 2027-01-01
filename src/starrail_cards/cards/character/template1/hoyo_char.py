"""HoYoLAB landscape character card."""

from __future__ import annotations

from hoyo.games.hsr.models.characters import OwnedCharacter
from hsr_opt.models.available_lightcones import CatalogLightCone
from PIL import Image

from ....assets_manager import Artwork
from ....i18n import localized
from ....models.options import CharacterOptions
from .._render import _render_character

_DEFAULT = CharacterOptions(template=1)


@localized
def render(
    data: OwnedCharacter,
    artwork: Artwork,
    *,
    options: CharacterOptions = _DEFAULT,
    cone: CatalogLightCone | None = None,
) -> Image.Image:
    """Draw one HoYoLAB build in landscape orientation.

    Args:
        data: Original single-character response.
        artwork: Public image bytes keyed by URL.
        options: Crop, identity settings and optional prepared score.
        cone: Matching catalog metadata for a replacement Light Cone.

    Returns:
        An RGB image containing the build and any requested benchmark panel.

    Raises:
        CardOptionError: The orientation or supplied score does not match.
    """
    return _render_character(data, artwork, options, 1, cone)
