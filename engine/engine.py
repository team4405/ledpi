"""Draws the frame for one mode at one moment."""

from dataclasses import dataclass

from engine.alliance import ALLIANCES
from engine.strip import Strip


@dataclass(frozen=True)
class Frame:
    """What the strip shows at one moment."""

    colors: list  # One (red, green, blue) for every LED, in wiring order.


class Engine:
    def __init__(self, season):
        self.season = season

    def draw(self, mode, alliance, connected, time):
        """Return the frame to show.

        mode: a name from the mode list, such as "READY".
        alliance: "red", "blue", or None when it isn't known yet.
        connected: True while the robot is connected. The strip is dark if not.
        time: seconds, always counting up.
        """
        strip = Strip(self.season.layout)
        if connected:
            self.season.patterns[mode](strip, ALLIANCES[alliance], time)
        return Frame(list(strip.colors))
