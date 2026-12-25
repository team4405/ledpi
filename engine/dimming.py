"""Dims a frame, so it stays inside the limits."""

from math import floor

# These are copies, made before any pattern runs. So a pattern that changes the
# numbers in engine.limits changes nothing here. This stops mistakes, not a
# pattern that is written to change the engine's own code. Only a review can.
from engine.limits import MAX_AMPS, MAX_BRIGHTNESS

# About how much current one LED uses, in mA.
COLOR_MA = 20  # For each of its three colors at full brightness.
LED_MA = 1  # For the LED itself, even a dark one.

MOST_LEDS = floor(MAX_AMPS * 1000 / LED_MA)  # More would go over the limit even when dark.


def dim(colors):
    """Return the colors inside both limits, and the current they needed.

    The current they needed is the amount before the current limit dimmed them.
    Every number is rounded down, so rounding can't push a frame over a limit.
    """
    colors = [tuple(floor(part * MAX_BRIGHTNESS) for part in color) for color in colors]
    needed_amps = estimate_amps(colors)

    total = _add_up(colors)
    most = max(0, floor((MAX_AMPS * 1000 - LED_MA * len(colors)) * 255 / COLOR_MA))
    if total > most:
        colors = [tuple(part * most // total for part in color) for color in colors]
    return colors, needed_amps


def estimate_amps(colors):
    """Estimate the current for a strip that shows these colors, in amps."""
    return (LED_MA * len(colors) + COLOR_MA * _add_up(colors) / 255) / 1000


def _add_up(colors):
    return sum(map(sum, colors))
