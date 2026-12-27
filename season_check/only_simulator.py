"""Hides what the simulator doesn't have: files of this repo, and parts of Python."""

import sys
from importlib.abc import MetaPathFinder
from importlib.machinery import ModuleSpec
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# simulator/worker.js gets these for the browser, and every mode's pattern.
SEASON = {"season.layout", "season.modes"}

# It gets no __init__.py for these. So here they are only folders, even if they have one.
FOLDERS = {"season": REPO / "season", "season.patterns": REPO / "season" / "patterns"}

# The parts of Python that the simulator doesn't have. The ones that only Windows has aren't
# here, because the check of a pull request can't find them either.
NOT_IN_THE_SIMULATOR = {
    "curses",
    "dbm",
    "ensurepip",
    "fcntl",
    "grp",
    "idlelib",
    "lzma",
    "pwd",
    "pydoc_data",
    "readline",
    "resource",
    "sqlite3",
    "ssl",
    "syslog",
    "termios",
    "tkinter",
    "turtle",
    "turtledemo",
    "venv",
}


class _Hide(MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        """Python asks this first. None means that Python has to look for the file itself."""
        if _is_hidden(name):
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        if name in FOLDERS:
            folder = ModuleSpec(name, None, is_package=True)
            folder.submodule_search_locations = [str(FOLDERS[name])]
            return folder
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
    if first in NOT_IN_THE_SIMULATOR:
        return True
    if first == "engine" or name in SEASON or name in FOLDERS:
        return False
    folder, _, file = name.rpartition(".")
    if folder == "season.patterns":
        return not (FOLDERS[folder] / f"{file}.py").is_file()
    return (REPO / first).is_dir() or (REPO / f"{first}.py").is_file()
