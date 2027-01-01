"""Exceptions raised at the card library boundary."""


class CardError(Exception):
    """Base exception for library failures. SDK exceptions retain their types."""


class CardOptionError(CardError, ValueError):
    """A template, option combination or data selection is invalid."""


class AssetError(CardError):
    """A required asset is missing, too large or undecodable."""


class RenderError(CardError):
    """The selected layout failed to draw the supplied data."""


class ClientClosedError(CardError, RuntimeError):
    """A card request was started after closing the client."""
