"""Hides the files of this repo that the simulator doesn't have."""

import sys
from importlib.abc import MetaPathFinder
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# simulator/worker.js gets these for the browser, and every mode's pattern.
SEASON = {"season", "season.layout", "season.modes", "season.patterns"}


class _Hide(MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        """Python asks this first. None means that Python has to look for the file itself."""
        if _is_hidden(name):
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return None


def hide_the_rest():
    """From now on, a pattern can import only what it can import in the simulator.

    A pattern has to work the same in both. The LED Pi has more files, so without this a
    pattern that needs one of them would seem to be fine.
    """
    sys.meta_path.insert(0, _Hide())
    for name in list(sys.modules):  # Python doesn't look for what it already has.
        if _is_hidden(name):
            del sys.modules[name]


def _is_hidden(name):
    first = name.partition(".")[0]
    if first == "engine" or name in SEASON or name.startswith("season.patterns."):
        return False
    return (REPO / first).is_dir() or (REPO / f"{first}.py").is_file()
