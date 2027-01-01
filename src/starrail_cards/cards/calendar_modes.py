"""Display styles for the four challenge modes in the HoYoLAB calendar."""

from dataclasses import dataclass

from .art import MUTED
from .utils import Color


@dataclass(frozen=True)
class Mode:
    """Display style shared by schedules, battle records and profile summaries.

    Attributes:
        name: English catalog key for the mode.
        icon: Filename stem of the packaged mode emblem.
        accent: RGB accent for the mode.
    """

    name: str
    icon: str
    accent: Color


MODES = {
    "ChallengeTypeStory": Mode("Pure Fiction", "pure-fiction", (134, 234, 212)),
    "ChallengeTypeChasm": Mode("Memory of Chaos", "memory-of-chaos", (164, 192, 255)),
    "ChallengeTypeBoss": Mode(
        "Apocalyptic Shadow", "apocalyptic-shadow", (235, 173, 255)
    ),
    "ChallengeTypePeak": Mode(
        "Anomaly Arbitration", "anomaly-arbitration", (255, 184, 124)
    ),
}
UNKNOWN = Mode("Endgame", "", MUTED)
