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
    return _raise_or_return(*read_modes(folder))


def load_layout(folder):
    """Read only the layout."""
    return _raise_or_return(*read_layout(folder))


def read_modes(folder):
    """Return the names in the mode list, and the Mistake that explains what is wrong.

    The names are None if the file can't be read. The Mistake is None if all is well.
    """
    path = Path(folder) / "modes.py"
    modes, mistake = _read_list(path, "MODES", "The mode list", _find_mode_mistakes)
    return modes and [mode for mode in modes if isinstance(mode, str)], mistake


def read_layout(folder):
    """Return the layout and the Mistake, like read_modes. The layout is None after a mistake."""
    path = Path(folder) / "layout.py"
    layout, mistake = _read_list(path, "LAYOUT", "The layout", _find_layout_mistakes)
    return None if mistake else layout, mistake


def _raise_or_return(items, mistake):
    if mistake:
        raise mistake
    return items


def _read_list(path, name, owner, find_mistakes):
    """Return one list from a file, and a Mistake that explains everything wrong with it."""
    items = None
    try:
        found = run_file(path).get(name)
        if not isinstance(found, list):
            raise Mistake(f"This file needs a list named {name}.")
        items = found
        if mistakes := list(find_mistakes(items)):
            raise Mistake("\n".join(mistakes))
    except (Exception, SystemExit) as problem:
        return items, Mistake(explain(problem, path, owner))
    return items, None


def _find_mode_mistakes(modes):
    for mode in modes:
        if not isinstance(mode, str):
            yield f"Each mode is a name in quotes. This one is {mode!r}."


def _find_layout_mistakes(layout):
    if not layout:
        yield "The layout is empty. Add at least one section."
    names = set()
    total = 0
    for number, section in enumerate(layout, start=1):
        name = section.get("name") if isinstance(section, dict) else None
        if not isinstance(name, str):
            yield f"Section {number} needs a name in quotes."
            continue
        if name in names:
            yield f"Two sections are named {name!r}. Each section needs its own name."
        names.add(name)
        leds = section.get("leds")
        if isinstance(leds, int) and leds > 0:
            total += leds
        else:
            yield f'The section {name!r} needs "leds", a whole number above 0.'
    if total > MOST_LEDS:
        yield (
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
    draw = run_file(path).get("draw")
    try:
        signature(draw).bind("strip", "alliance", "time")
    except (TypeError, ValueError):
        raise Mistake(
            "A pattern needs a function that starts like this: def draw(strip, alliance, time):",
            line=draw.__code__.co_firstlineno if isfunction(draw) else None,
        ) from None
    return draw


def run_file(path):
    """Run one Python file and return the names it defines."""
    names = {"__name__": path.stem}
    # "utf-8-sig" also reads a file that starts with an invisible mark, as some Windows
    # editors save it.
    exec(compile(path.read_text(encoding="utf-8-sig"), str(path), "exec"), names)
    return names
