"""Reads a season: the mode list, the layout and one pattern for each mode."""

from dataclasses import dataclass
from inspect import isfunction, signature
from pathlib import Path

from engine.dimming import MOST_LEDS
from engine.explain import explain
from engine.mistakes import Mistake


@dataclass(frozen=True)
class Season:
    modes: list
    layout: list
    patterns: dict  # A Pattern for each mode.


class Pattern:
    """One mode's pattern.

    Its file runs the first time the pattern is drawn, not before. So a file
    with a mistake, or one that never ends, can't stop the other modes.
    """

    def __init__(self, path):
        self.path = path
        self._draw = None

    def draw(self, strip, alliance, time):
        if self._draw is None:
            self._draw = _find_draw(self.path)
        self._draw(strip, alliance, time)


def load_season(folder):
    """Read a season from its folder.

    The files are read again on every call, so a changed pattern is picked up
    without starting Python again. A mistake in the mode list or the layout is
    raised as a Mistake. A mistake in a pattern waits until it is drawn.
    """
    folder = Path(folder)
    modes = load_modes(folder)
    layout = load_layout(folder)
    patterns = {mode: load_pattern(folder, mode) for mode in modes}
    return Season(modes, layout, patterns)


def load_modes(folder):
    """Read only the mode list."""
    return _load_list(Path(folder) / "modes.py", "MODES", "The mode list", _check_modes)


def load_layout(folder):
    """Read only the layout."""
    return _load_list(Path(folder) / "layout.py", "LAYOUT", "The layout", _check_layout)


def _load_list(path, name, owner, check):
    """Read one list from a file. Raise a Mistake that explains anything wrong with it."""
    try:
        items = _run(path).get(name)
        if not isinstance(items, list):
            raise Mistake(f"This file needs a list named {name}.")
        check(items)
        return items
    except (Exception, SystemExit) as problem:
        raise Mistake(explain(problem, path, owner)) from problem


def _check_modes(modes):
    for mode in modes:
        if not isinstance(mode, str):
            raise Mistake(f"Each mode is a name in quotes. This one is {mode!r}.")


def _check_layout(layout):
    names = set()
    for number, section in enumerate(layout, start=1):
        name = section.get("name") if isinstance(section, dict) else None
        if not isinstance(name, str):
            raise Mistake(f"Section {number} needs a name in quotes.")
        if name in names:
            raise Mistake(f"Two sections are named {name!r}. Each section needs its own name.")
        names.add(name)
        leds = section.get("leds")
        if not isinstance(leds, int) or leds < 1:
            raise Mistake(f'The section {name!r} needs "leds", a whole number above 0.')
    total = sum(section["leds"] for section in layout)
    if total > MOST_LEDS:
        raise Mistake(
            f"The strip has {total} LEDs. The limit is {MOST_LEDS}. "
            "More LEDs go over the current limit, even when they are dark."
        )


def pattern_path(folder, mode):
    """The file that holds a mode's pattern, such as patterns/ready.py."""
    return Path(folder) / "patterns" / f"{mode.lower()}.py"


def load_pattern(folder, mode):
    """Get only one mode's pattern."""
    return Pattern(pattern_path(folder, mode))


def _find_draw(path):
    draw = _run(path).get("draw")
    try:
        signature(draw).bind("strip", "alliance", "time")
    except (TypeError, ValueError):
        raise Mistake(
            "A pattern needs a function that starts like this: def draw(strip, alliance, time):",
            line=draw.__code__.co_firstlineno if isfunction(draw) else None,
        ) from None
    return draw


def _run(path):
    """Run one Python file and return the names it defines."""
    names = {"__name__": path.stem}
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), names)
    return names
