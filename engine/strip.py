"""What a pattern draws on: a strip made of named sections.

README.md and the glossary in simulator/index.html list the helpers. If you add, remove or
change one, a test fails until you change it in both places.
"""

from colorsys import hsv_to_rgb
from math import cos, floor, isfinite, pi
from reprlib import repr as short

from engine.mistakes import Mistake, did_you_mean

# How bright a pulse is at its dimmest. 1 is full brightness.
DIMMEST = 0.1


class Leds:
    """The helpers for drawing. The whole strip and every section have them."""

    __slots__ = ()

    def __setattr__(self, name, value):
        """Setting a name that isn't ours is an error, not a silent mistake."""
        if name not in self.__slots__:
            self[name] = value
        super().__setattr__(name, value)

    def __setitem__(self, name, value):
        raise Mistake("You can't set this with =. Use a helper, such as strip.fill((0, 255, 0)).")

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
        _check_numbers(time=time, speed=speed, length=length, gap=gap)
        if length <= 0:
            raise Mistake("length must be more than 0. It is how many LEDs are lit in each group.")
        if gap < 0:
            raise Mistake("gap can't be less than 0. It is how many LEDs are dark in each gap.")
        moved = floor(time * speed)
        lit = [(led - moved) % (length + gap) < length for led in range(len(self))]
        self._show([color if on else (0, 0, 0) for on in lit])

    def pulse(self, color, time, seconds=2):
        """Fade the color down and back up, again and again.

        seconds: how long one fade down and up takes.
        """
        _check_repeat(time, seconds)
        wave = (1 + cos(2 * pi * time / seconds)) / 2  # From 1 down to 0 and back.
        brightness = DIMMEST + (1 - DIMMEST) * wave
        self.fill([part * brightness for part in _checked(color)])

    def rainbow(self, time, seconds=10, brightness=1):
        """Spread a rainbow over the LEDs, and move it along.

        seconds: how long the rainbow takes to come back to where it was.
        brightness: from 0 to 1. A smaller number makes the rainbow darker.
        """
        _check_repeat(time, seconds)
        _check_numbers(brightness=brightness)
        if not 0 <= brightness <= 1:
            raise Mistake("brightness must be from 0 to 1. A smaller number is darker.")
        moved = time / seconds
        colors = [rainbow_color(led / len(self) - moved) for led in range(len(self))]
        self._show([[part * brightness for part in color] for color in colors])


class Section(Leds):
    """A named run of LEDs. Every LED starts dark."""

    __slots__ = ("_colors",)

    def __init__(self, length):
        self._colors = [(0, 0, 0)] * length

    def __len__(self):
        return len(self._colors)

    def __getitem__(self, led):
        raise Mistake("You can't pick one LED. A helper draws on a whole section.")

    def _show(self, colors):
        self._colors = colors


class Strip(Leds):
    """The whole strip. Get one section by its name, such as strip["left"]."""

    __slots__ = ("_layout", "_sections")

    def __init__(self, layout):
        # A copy that can't be changed, so no pattern can change the season's layout.
        self._layout = tuple((part["name"], part["leds"]) for part in layout)
        self._sections = {name: Section(leds) for name, leds in self._layout}

    def __getitem__(self, name):
        if name in self.section_names:
            return self._sections[name]
        raise Mistake(
            f"There is no section named {short(name)}.{did_you_mean(name, self.section_names)} "
            f"The sections are {', '.join(map(repr, self.section_names))}."
        )

    def __call__(self, *values):
        raise Mistake('Use square brackets for a section, such as strip["ring"].')

    @property
    def section_names(self):
        """The name of every section, in wiring order."""
        return list(self._sections)

    def __len__(self):
        return sum(leds for _, leds in self._layout)

    def _show(self, colors):
        first = 0
        for name, leds in self._layout:
            end = first + leds
            self._sections[name]._show(colors[first:end])
            first = end

    @property
    def colors(self):
        """The color of every LED, in wiring order.

        Everything is checked again here. This finds a bad color, or a section with
        the wrong number of colors, which would move the sections after it. It can't
        stop a pattern that changes the strip's private names on purpose.
        """
        colors = []
        for name, leds in self._layout:
            section_colors = self._sections[name]._colors
            if len(section_colors) != leds:
                raise Mistake(
                    f"The section {name!r} has {leds} LEDs, but got {len(section_colors)} colors."
                )
            colors.extend(_checked(color) for color in section_colors)
        return tuple(colors)


def rainbow_color(place):
    """The color at one place in the rainbow. It starts again at every whole number."""
    return _checked([255 * part for part in hsv_to_rgb(place % 1, 1, 1)])


def _checked(color):
    """Return the color in whole numbers, or explain what is wrong with it."""
    try:
        red, green, blue = color
        if all(0 <= part <= 255 for part in (red, green, blue)):
            return (round(red), round(green), round(blue))
    except (TypeError, ValueError):
        pass
    raise Mistake(
        f"A color is three numbers from 0 to 255, such as (0, 255, 0). This one is {short(color)}."
    )


def _check_numbers(**values):
    for name, value in values.items():
        try:
            if isfinite(value):
                continue
        except TypeError:
            pass
        raise Mistake(f"{name} must be a number. This one is {short(value)}.")


def _check_repeat(time, seconds):
    _check_numbers(time=time, seconds=seconds)
    if seconds == 0:
        raise Mistake("seconds can't be 0. It is how long one trip or one fade takes.")
