"""The built-in patterns and the fallback.

Each one is a draw function, like a student's. These may also set LEDs one by one.
"""

from engine.strip import rainbow_color

WHITE = (255, 255, 255)
PURPLE = (128, 0, 255)
YELLOW = (255, 200, 0)
BLOCK = 4  # How many LEDs are in one block.


def no_connection(strip, alliance, time):
    """A slow white pulse. No mode may look like this."""
    strip.pulse(WHITE, time, seconds=4)


def unknown_mode(strip, alliance, time):
    """Purple and yellow blocks, for a mode that isn't in the mode list."""
    strip._show([PURPLE if led // BLOCK % 2 == 0 else YELLOW for led in range(len(strip))])


def section_test(strip, alliance, time):
    """Each section in its own color, spread evenly around the rainbow."""
    names = strip.section_names
    for number, name in enumerate(names):
        strip[name].fill(rainbow_color(number / len(names)))


def fallback(strip, alliance, time):
    """The plain alliance color, in place of a pattern that crashed."""
    strip.fill(alliance.color)
