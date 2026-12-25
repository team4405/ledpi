"""Reads a season: the mode list, the layout and one pattern for each mode."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Season:
    modes: list
    layout: list
    patterns: dict


def load_season(folder):
    """Read a season from its folder.

    The files are read again on every call, so a changed pattern is picked up
    without starting Python again.
    """
    folder = Path(folder)
    modes = load_modes(folder)
    layout = load_layout(folder)
    patterns = {mode: _load_pattern(pattern_path(folder, mode)) for mode in modes}
    return Season(modes, layout, patterns)


def load_modes(folder):
    """Read only the mode list."""
    return _run(Path(folder) / "modes.py")["MODES"]


def load_layout(folder):
    """Read only the layout."""
    return _run(Path(folder) / "layout.py")["LAYOUT"]


def pattern_path(folder, mode):
    """The file that holds a mode's pattern, such as patterns/ready.py."""
    return Path(folder) / "patterns" / f"{mode.lower()}.py"


def _load_pattern(path):
    names = _run(path)
    if "draw" not in names:
        raise ValueError(f"{path.name} needs a function named draw.")
    return names["draw"]


def _run(path):
    """Run one Python file and return the names it defines."""
    names = {"__name__": path.stem}
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), names)
    return names
