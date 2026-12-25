"""What a pattern draws on: a strip made of named sections."""


class Section:
    """A named run of LEDs. Every LED starts dark."""

    # Setting any other name on a section is an error, not a silent mistake.
    __slots__ = ("_colors",)

    def __init__(self, length):
        self._colors = [(0, 0, 0)] * length

    def fill(self, color):
        """Give every LED in this section the same color."""
        self._colors = [_checked(color)] * len(self._colors)


class Strip:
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
