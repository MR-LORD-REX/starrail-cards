"""Public client namespace following the hoyo-py convention."""

from .clients import EnkaCards, HoyolabCards


class StarrailCards:
    """Select a card provider using the same class aliases as Hoyo.

    Attributes:
        EnkaCards: Public Enka showcase and character client.
        HoyolabCards: HoYoLAB roster, character, calendar, battle and progress client.
    """

    EnkaCards = EnkaCards
    HoyolabCards = HoyolabCards
