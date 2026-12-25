"""The real strip. This is the only file that uses its hardware.

It has the same show and close as the pretend strip, and no choices of its own. Only the
bench test can show that it works, because the tests use a pretend library.
"""

import atexit
import os
import sys

from led_pi.board import explain_unknown_board

# The library can dim the strip too. This is its brightest, which changes no color, because
# only the engine decides the brightness.
UNCHANGED = 255


class StripProblem(Exception):
    """The strip can't start. The message says what to do."""


class RealStrip:
    def __init__(self, layout, settings):
        try:
            import rpi_ws281x
        except ModuleNotFoundError:
            raise StripProblem(
                "This computer doesn't have the package for the real strip.\n"
                "On a laptop, add --pretend-strip.\n"
                "On the LED Pi, run set_up_led_pi.sh again. docs/set-up-led-pi.md has the steps."
            ) from None

        if settings.chip == "SK6812W":  # It also has a white light, which stays dark.
            order = f"SK6812_STRIP_{settings.color_order}W"
        else:
            order = f"WS2811_STRIP_{settings.color_order}"
        self._strip = rpi_ws281x.PixelStrip(
            sum(section["leds"] for section in layout),
            settings.data_pin,
            brightness=UNCHANGED,
            strip_type=getattr(rpi_ws281x.ws, order),
        )
        try:
            self._strip.begin()
        except RuntimeError as problem:
            # The library also cleans up when Python ends, and that crashes Python if the
            # strip never started.
            atexit.unregister(self._strip._cleanup)
            raise StripProblem(_explain(str(problem))) from None

    def show(self, colors):
        """Show one color for each LED, in wiring order. Each is (red, green, blue)."""
        for led, color in enumerate(colors):
            red, green, blue = map(int, color)  # The library takes no other kind of number.
            self._strip[led] = red << 16 | green << 8 | blue
        self._strip.show()

    def close(self):
        """Nothing to do. When Python ends, the library sends the last frame and stops."""


def _explain(problem):
    if "Hardware revision" in problem:
        return explain_unknown_board()
    if os.geteuid() != 0:
        return (
            f"The strip didn't start, because only root can use the strip. Run:\n"
            f"    sudo {sys.executable} {sys.argv[0]}\n"
            f"The library says: {problem}"
        )
    return f"The strip didn't start. Check DATA_PIN in season/settings.py.\nThe library says: {problem}"
