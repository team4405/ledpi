"""What a pattern draws on: a strip made of named sections."""

from colorsys import hsv_to_rgb
from math import cos, floor, pi

# How bright a pulse is at its dimmest. 1 is full brightness.
DIMMEST = 0.1


class Leds:
    """The helpers for drawing. The whole strip and every section have them."""

    __slots__ = ()

    def fill(self, color):
        """Give every LED the same color."""
        self._show([_checked(color)] * len(self))

    def chase(self, color, time, speed=8, length=4, gap=4):
        """Move groups of lit LEDs along.

        speed: LEDs per second. A number below 0 moves them the other way.
        length: how many LEDs are lit in each group.
        gap: how many LEDs are dark between two groups.
        """
        color = _checked(color)
        moved = floor(time * speed)
        lit = [(led - moved) % (length + gap) < length for led in range(len(self))]
        self._show([color if on else (0, 0, 0) for on in lit])

    def pulse(self, color, time, seconds=2):
        """Fade the color down and back up, again and again.

        seconds: how long one fade down and up takes.
        """
        wave = (1 + cos(2 * pi * time / seconds)) / 2  # From 1 down to 0 and back.
        brightness = DIMMEST + (1 - DIMMEST) * wave
        self.fill([part * brightness for part in _checked(color)])

    def rainbow(self, time, seconds=10):
        """Spread a rainbow over the LEDs, and move it along.

        seconds: how long the rainbow takes to come back to where it was.
        """
        hues = [(led / len(self) - time / seconds) % 1 for led in range(len(self))]
        self._show([_checked([255 * part for part in hsv_to_rgb(hue, 1, 1)]) for hue in hues])


class Section(Leds):
    """A named run of LEDs. Every LED starts dark."""

    # Setting any other name on a section is an error, not a silent mistake.
    __slots__ = ("_colors",)

    def __init__(self, length):
        self._colors = [(0, 0, 0)] * length

    def __len__(self):
        return len(self._colors)

    def _show(self, colors):
        self._colors = colors


class Strip(Leds):
    """The whole strip. Get one section by its name, such as strip["left"]."""

    def __init__(self, layout):
        self._layout = layout
        self._sections = {}
        for part in layout:
            name = part["name"]
            if name in self._sections:
                raise ValueError(f"The layout has more than one section named {name!r}.")
            self._sections[name] = Section(part["leds"])

    def __getitem__(self, name):
        return self._sections[name]

    def __len__(self):
        return sum(part["leds"] for part in self._layout)

    def _show(self, colors):
        first = 0
        for part in self._layout:
            end = first + part["leds"]
            self._sections[part["name"]]._show(colors[first:end])
            first = end

    @property
    def colors(self):
        """The color of every LED, in wiring order.

        Everything is checked again here, so no pattern can send the strip a
        bad color or move the sections after it.
        """
        colors = []
        for part in self._layout:
            name, leds = part["name"], part["leds"]
            section_colors = self._sections[name]._colors
            if len(section_colors) != leds:
                raise ValueError(
                    f"The section {name!r} has {leds} LEDs, but got {len(section_colors)} colors."
                )
            colors.extend(_checked(color) for color in section_colors)
        return tuple(colors)


def _checked(color):
    """Return the color in whole numbers, or explain what is wrong with it."""
    try:
        red, green, blue = color
        if all(0 <= part <= 255 for part in (red, green, blue)):
            return (round(red), round(green), round(blue))
    except (TypeError, ValueError):
        pass
    raise ValueError(
        f"A color is three numbers from 0 to 255, such as (0, 255, 0). This one is {color!r}."
    )
