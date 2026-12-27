"""Checks that the simulator can draw every section of the layout."""

from math import isfinite

from engine.mistakes import Mistake


def check_places(layout):
    """Raise a Mistake that lists every section without a good place in the drawing.

    simulator/strip.js reads the places. The patterns and the LED Pi don't need them.
    """
    mistakes = [
        f"The section {section['name']!r} needs a place in the drawing: a start and an end "
        'for a line, such as "start": (0, 0), "end": (0, 100), or a center and a radius for '
        'a ring, such as "center": (50, 65), "radius": 12.'
        for section in layout
        if not _has_place(section)
    ] + [
        f"The section {section['name']!r} is a line, so it can't start and end at the same point."
        for section in layout
        if section["leds"] > 1 and _has_place(section) and _is_only_a_point(section)
    ]
    if mistakes:
        raise Mistake("\n".join(mistakes))


def _has_place(section):
    if "start" in section and "end" in section:
        return _is_point(section["start"]) and _is_point(section["end"])
    radius = section.get("radius")
    return _is_point(section.get("center")) and _is_number(radius) and radius > 0


def _is_only_a_point(section):
    if "start" not in section or "end" not in section:
        return False
    return list(section["start"]) == list(section["end"])


def _is_point(value):
    return isinstance(value, (list, tuple)) and len(value) == 2 and all(map(_is_number, value))


def _is_number(value):
    return type(value) in (int, float) and isfinite(value)
