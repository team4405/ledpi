"""Draws the frame for one mode at one moment."""

from dataclasses import dataclass

from engine import built_in
from engine.alliance import ALLIANCES
from engine.dimming import dim, estimate_amps
from engine.explain import explain
from engine.strip import Strip


@dataclass(frozen=True)
class Frame:
    """What the strip shows at one moment."""

    colors: list  # One (red, green, blue) for every LED, in wiring order.
    amps: float  # The estimated current for these colors.
    needed_amps: float  # The same, before the current limit dimmed the frame.
    dimmed: bool  # True if the current limit dimmed the frame.
    error: str | None  # What went wrong, only on the first frame after a crash.
    fallback: bool  # True while the fallback stands in for a pattern that crashed.
    out_of_memory: bool  # True if the error is that there was no memory left.


class Engine:
    def __init__(self, season):
        self.season = season
        self._mode = None  # The last mode the robot asked for.
        self._crashed = None  # The pattern that crashed since the mode last changed.

    def draw(self, mode, alliance, connected, time):
        """Return the frame to show.

        A pattern that crashes isn't run again until the mode changes, or until
        the season has a new pattern for that mode.

        mode: the name the robot sent, such as "READY". None until the first one arrives.
        alliance: "red", "blue", or None when it isn't known yet.
        connected: True while the robot is connected.
        time: seconds, always counting up.
        """
        alliance = ALLIANCES[alliance]
        if mode is None or not connected:
            return self._frame(built_in.no_connection, alliance, time)
        if mode != self._mode:
            self._mode = mode
            self._crashed = None
        if mode not in self.season.modes:
            return self._frame(built_in.unknown_mode, alliance, time)

        pattern = self.season.patterns[mode]
        error, out_of_memory = None, False
        if pattern is not self._crashed:
            try:
                return self._frame(pattern.draw, alliance, time)
            except (Exception, SystemExit) as problem:  # Even exit() must not stop the LEDs.
                self._crashed = pattern
                error = explain(problem, pattern.path, f"The {mode} pattern", drawing=True)
                out_of_memory = isinstance(problem, MemoryError)
        return self._frame(built_in.fallback, alliance, time, error, True, out_of_memory)

    def give_up(self, mode):
        """Show the fallback for this mode, as if its pattern had just crashed.

        The engine can't stop a pattern that never ends. The program that runs
        the engine has to stop it, and then call this.
        """
        self._mode = mode
        self._crashed = self.season.patterns[mode]

    def draw_section_test(self):
        """Return a frame with each section in its own color."""
        return self._frame(built_in.section_test, ALLIANCES[None], time=0)

    def _frame(self, draw, alliance, time, error=None, fallback=False, out_of_memory=False):
        """Draw on a new strip, then apply the limits. Every frame is made here."""
        strip = Strip(self.season.layout)
        draw(strip, alliance, time)
        colors, needed_amps = dim(strip.colors)
        amps = estimate_amps(colors)
        dimmed = needed_amps > amps
        return Frame(colors, amps, needed_amps, dimmed, error, fallback, out_of_memory)
