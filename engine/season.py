"""Reads a season: the mode list, the layout and one pattern for each mode."""

import ast
from dataclasses import dataclass
from inspect import (
    isasyncgenfunction,
    iscoroutinefunction,
    isfunction,
    isgeneratorfunction,
    signature,
)
from pathlib import Path

from engine.dimming import MOST_LEDS
from engine.explain import explain
from engine.mistakes import Mistake

# What a file that never runs may be made of: lists, numbers and text.
PLAIN = (ast.List, ast.Tuple, ast.Dict, ast.Constant, ast.UnaryOp, ast.unaryop, ast.expr_context)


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

    This never runs the file. The LED Pi program is still root when it reads it, and the
    file could run a pattern, such as by importing it.
    """
    path = Path(folder) / "modes.py"
    modes, mistake = _read_list(path, "MODES", "The mode list", _find_mode_mistakes)
    return modes and [mode for mode in modes if isinstance(mode, str)], mistake


def read_layout(folder):
    """Return the layout and the Mistake, like read_modes. The layout is None after a mistake.

    This never runs the file either. Someone who may approve a layout may not be someone who
    can change what root does.
    """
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
        found = _read_plain_file(path).get(name)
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
    # draw can also be an object that works like a function. Its lines are in __call__.
    lines = draw if isfunction(draw) else getattr(draw, "__call__", None)
    code = getattr(lines, "__code__", None)
    line = code.co_firstlineno if code else None
    try:
        signature(draw).bind("strip", "alliance", "time")
    except (TypeError, ValueError):
        raise Mistake(
            "A pattern needs a function that starts like this: def draw(strip, alliance, time):",
            line,
        ) from None
    # Python would only get these ready, and never run the lines in them.
    if iscoroutinefunction(lines) or isasyncgenfunction(lines):
        raise Mistake("This function would never draw. Take out the word async.", line)
    if isgeneratorfunction(lines):
        raise Mistake("This function would never draw. Take yield out of it.", line)
    return draw


def run_file(path):
    """Run one Python file and return the names it defines."""
    names = {"__name__": path.stem}
    exec(compile(_read_text(path), str(path), "exec"), names)
    return names


def _read_plain_file(path):
    """Return the names in a Python file that has only plain values, without running it."""
    names, others = {}, []
    for part in ast.parse(_read_text(path), str(path)).body:
        match part:
            case ast.Assign(targets=[ast.Name(id=name)], value=value):
                names[name] = _read_plain(value)
            case ast.Expr(value=ast.Constant()):
                pass  # The text at the top that says what the file is for.
            case _:
                others.append(part.lineno)
    if names and others:
        only = " and ".join(names)
        raise Mistake(f"This file can have only the list {only}. Take this line out.", others[0])
    return names


def _read_plain(value):
    """Return the value that this code stands for. It can't be anything that has to run."""
    line = next((part.lineno for part in ast.walk(value) if not isinstance(part, PLAIN)), None)
    if line is None:
        try:
            return ast.literal_eval(value)
        except (TypeError, ValueError):  # Such as a list as a name, or a minus before text.
            line = value.lineno
    raise Mistake("Use only plain numbers and text in quotes here. No code runs in this file.", line)


def _read_text(path):
    # "utf-8-sig" also reads a file that starts with an invisible mark, as some Windows
    # editors save it.
    return path.read_text(encoding="utf-8-sig")
