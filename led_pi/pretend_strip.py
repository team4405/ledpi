"""A strip for a laptop. It draws the LEDs in the terminal.

If the output goes to a file or to another program, it writes lines of text instead.
"""

import os
import shutil
import sys
from itertools import groupby
from time import monotonic

from engine.limits import MAX_BRIGHTNESS

SECONDS_BETWEEN_DRAWINGS = 0.1


class PretendStrip:
    def __init__(self, layout):
        self._sections = [(section["name"], section["leds"]) for section in layout]
        self._in_terminal = sys.stdout.isatty()
        self._last = None  # The colors in the newest drawing, and when it was made.
        self._last_at = 0
        if self._in_terminal and os.name == "nt":
            os.system("")  # Some Windows terminals show colors only after this.

    def show(self, colors):
        """Show one color for each LED, in wiring order. Each is (red, green, blue)."""
        colors = [tuple(color) for color in colors]
        dark = not any(map(any, colors))  # Never skip this, because it can be the last one.
        if colors == self._last or (
            not dark and monotonic() - self._last_at < SECONDS_BETWEEN_DRAWINGS
        ):
            return
        self._last, self._last_at = colors, monotonic()
        sections = []
        for name, leds in self._sections:
            sections.append((name, colors[:leds]))
            colors = colors[leds:]
        print(_draw(sections) if self._in_terminal else _write(sections), end="", flush=True)

    def close(self):
        pass


def _write(sections):
    """Return a line of text, such as "Strip: ring 16x007f00, left 3x000000 40x7f0000"."""
    parts = []
    for name, colors in sections:
        runs = [f"{len(list(run))}x{bytes(color).hex()}" for color, run in groupby(colors)]
        parts.append(" ".join([name, *runs]))
    return f"Strip: {', '.join(parts)}\n"


def _draw(sections):
    """Return a drawing with a block for each LED. The next drawing goes over it."""
    label = max(len(name) for name, _ in sections) + 2
    width = max(10, shutil.get_terminal_size().columns - label - 1)
    rows = []
    for name, colors in sections:
        for first in range(0, len(colors), width):
            blocks = "".join(
                f"\x1b[38;5;{_find_code(color)}m" + "\u2588" * len(list(run))
                for color, run in groupby(colors[first : first + width])
            )
            rows.append(f"{'' if first else name:{label}}{blocks}\x1b[0m\x1b[K\n")
    return "".join(rows) + f"\x1b[{len(rows)}A"


def _find_code(color):
    """Return the closest of the 216 colors that nearly every terminal has.

    The brightness limit makes every color darker, so this makes them brighter again, as
    the simulator does. A dark LED is gray, so it can be seen on a dark background.
    """
    if not any(color):
        return 236
    red, green, blue = [
        min(5, max(0, round((part / MAX_BRIGHTNESS - 55) / 40))) for part in color
    ]
    return 16 + 36 * red + 6 * green + blue
