"""Copies the repo for the tests, with a small season, so they don't depend on the real one."""

import shutil
from pathlib import Path

REPO = Path(__file__).parents[1]

SETTINGS = {
    "ROBOT_ADDRESS": "10.0.0.2",
    "DATA_PIN": 18,
    "CHIP": "WS2812",
    "COLOR_ORDER": "GRB",
}


def copy_repo(folder, *names):
    """Make a folder with these files and folders of the repo, and an empty season."""
    no_cache = shutil.ignore_patterns("__pycache__")
    for name in names:
        if (REPO / name).is_dir():
            shutil.copytree(REPO / name, folder / name, ignore=no_cache)
        else:
            shutil.copy(REPO / name, folder)
    (folder / "season").mkdir()


def write_settings(folder, **changes):
    """Write a season's settings. changes: the values to use in place of the usual ones."""
    settings = {**SETTINGS, **changes}
    text = "".join(f"{name} = {value!r}\n" for name, value in settings.items())
    (Path(folder) / "settings.py").write_text(text, encoding="utf-8")


def write_season(folder, layout, patterns):
    """Write a season's files.

    layout: the sections, such as [{"name": "ring", "leds": 2}]. Only the
        simulator and check.py need a place for each one.
    patterns: the source code of each mode's pattern, such as {"AUTO": "..."}.
    """
    folder = Path(folder)
    (folder / "patterns").mkdir(exist_ok=True)
    (folder / "modes.py").write_text(f"MODES = {list(patterns)!r}\n", encoding="utf-8")
    (folder / "layout.py").write_text(f"LAYOUT = {layout!r}\n", encoding="utf-8")
    write_settings(folder)
    for mode, source in patterns.items():
        path = folder / "patterns" / f"{mode.lower()}.py"
        path.write_text(source, encoding="utf-8", newline="")
