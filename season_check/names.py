"""Checks the names in the mode list, and that each mode has its own pattern."""

import ast
import re

from engine import pattern_path
from engine.mistakes import did_you_mean
from season_check.problem import Problem

# Words that Java keeps for itself, so a mode can't have them. Capital letters are fine.
JAVA_WORDS = set(
    """
    _ abstract assert boolean break byte case catch char class const continue default do
    double else enum extends false final finally float for goto if implements import
    instanceof int interface long native new null package private protected public return
    short static strictfp super switch synchronized this throw throws transient true try
    void volatile while
    """.split()
)


def check_names(folder, modes):
    """Return every Problem with the names in the mode list."""
    file = f"{folder.name}/modes.py"
    if not modes:
        return [Problem(file, None, "The mode list is empty. Add at least one mode.")]

    lines = _find_lines(folder / "modes.py")
    problems = []
    first_modes = {}  # The first mode that uses each pattern file.
    for mode in dict.fromkeys(modes):
        places = lines.get(mode, [None])  # None if the name isn't in quotes in the file.
        first, last = places[0], places[-1]
        if modes.count(mode) > 1:
            text = f"The mode {mode!r} is in the list more than once. Keep only one."
            problems.append(Problem(file, last, text))
        if wrong := _find_wrong_name(mode):
            problems.append(Problem(file, first, f"{mode!r} can't be a mode's name. {wrong}"))
        pattern = pattern_path(folder, mode).name
        if (other := first_modes.setdefault(pattern, mode)) != mode:
            text = (
                f"The modes {other!r} and {mode!r} have the same pattern, {pattern}. "
                "Capital letters don't make a new name. Change one of them."
            )
            problems.append(Problem(file, first, text))
    return problems


def check_patterns(folder, modes, files):
    """Return a Problem for each mode without a pattern, and each pattern without a mode.

    files: the path of every pattern file.
    """
    needed = {mode: pattern_path(folder, mode).name for mode in dict.fromkeys(modes)}
    there = {path.name for path in files}  # Exact, because the LED Pi cares about capitals.
    unused = sorted(there - set(needed.values()))
    lines = _find_lines(folder / "modes.py")

    problems = []
    for mode, file in needed.items():
        if file not in there:
            text = f"The mode {mode!r} has no pattern."
            if not _find_wrong_name(mode):
                text += f" It needs the file {folder.name}/patterns/{file}."
                text += did_you_mean(file, unused)
            line = lines.get(mode, [None])[0]
            problems.append(Problem(f"{folder.name}/modes.py", line, text))

    missing = set(needed.values()) - there
    for file in unused:
        text = (
            f"No mode uses {file}, so it never shows.{did_you_mean(file, missing)}\n"
            "Give it the name of its mode in small letters, add its mode to modes.py, or delete it."
        )
        problems.append(Problem(f"{folder.name}/patterns/{file}", None, text))
    return problems


def _find_wrong_name(mode):
    """Say why Java can't use this name, or return None if it can."""
    if mode in JAVA_WORDS:
        return f"Java uses {mode!r} for something else. Pick another name."
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", mode):
        return (
            "The robot code uses it in Java. Use only letters from A to Z, numbers and _, "
            "and don't start with a number."
        )
    return None


def _find_lines(path):
    """Return the lines where each text in quotes is, in order."""
    lines = {}
    for part in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(part, ast.Constant) and isinstance(part.value, str):
            lines.setdefault(part.value, []).append(part.lineno)
    return lines
