"""Writes small seasons for the tests, so they don't depend on the real one."""

from pathlib import Path


def write_season(folder, layout, patterns):
    """Write a season's files.

    layout: the LEDs in each section, such as [("ring", 2), ("side", 3)].
    patterns: the source code of each mode's pattern, such as {"AUTO": "..."}.
    """
    folder = Path(folder)
    (folder / "patterns").mkdir(exist_ok=True)
    sections = [{"name": name, "leds": leds} for name, leds in layout]
    (folder / "modes.py").write_text(f"MODES = {list(patterns)!r}\n", encoding="utf-8")
    (folder / "layout.py").write_text(f"LAYOUT = {sections!r}\n", encoding="utf-8")
    for mode, source in patterns.items():
        path = folder / "patterns" / f"{mode.lower()}.py"
        path.write_text(source, encoding="utf-8")
