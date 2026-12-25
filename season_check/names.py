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


def check_names(folder, modes, files):
    """Return every Problem with the names of the modes and the pattern files.

    modes: every name in the mode list.
    files: the path of every pattern file.
    """
    mode_file = f"{folder.name}/modes.py"
    if not modes:
        return [Problem(mode_file, None, "The mode list is empty. Add at least one mode.")]

    needed = {mode: pattern_path(folder, mode).name for mode in dict.fromkeys(modes)}
    there = {path.name for path in files}  # Exact, because the LED Pi cares about capitals.
    unused = sorted(there - set(needed.values()))
    lines = _find_lines(folder / "modes.py")

    problems = []
    first_modes = {}  # The first mode that uses each file.
    for mode, file in needed.items():
        places = lines.get(mode, [])
        first, last = (places[0], places[-1]) if places else (None, None)
        if modes.count(mode) > 1:
            text = f"The mode {mode!r} is in the list more than once. Keep only one."
            problems.append(Problem(mode_file, last, text))
        if wrong := _find_wrong_name(mode):
            problems.append(Problem(mode_file, first, f"{mode!r} can't be a mode's name. {wrong}"))
        if (other := first_modes.setdefault(file, mode)) != mode:
            text = (
                f"The modes {other!r} and {mode!r} have the same pattern, {file}. "
                "Capital letters don't make a new name. Change one of them."
            )
            problems.append(Problem(mode_file, first, text))
        if file not in there:
            text = f"The mode {mode!r} has no pattern."
            if not wrong:
                text += f" It needs the file {folder.name}/patterns/{file}."
                text += did_you_mean(file, unused)
            problems.append(Problem(mode_file, first, text))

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
