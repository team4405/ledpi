"""Says which version of the code a folder has.

led_pi/version.txt has the commit. In the repo, that file has only a placeholder. Git fills
it in when GitHub makes a download, and deploy.py fills it in for the LED Pi. The first
line is the commit, its date and its title. The second line can say what else is in it.

It is also a command:   python3 version.py FOLDER
"""

import re
import sys
from pathlib import Path

VERSION_FILE = "led_pi/version.txt"

# What the second line can be, and what a person reads.
CHANGED = "changed"
UNSURE = "unsure"
NOTES = {CHANGED: " + uncommitted changes", UNSURE: " + maybe uncommitted changes"}


def is_marked(folder):
    """False if the file still has only the placeholder, or if there is no file."""
    return bool(lines := _read_lines(folder)) and not lines[0].startswith("$Format")


def describe(folder):
    """Return a text such as "1234567, ID 0a1b2c3d4e5f (2027-02-03, Make READY green)"."""
    folder = Path(folder).resolve()
    lines = _read_lines(folder)
    found = re.fullmatch(r"([0-9a-f]{7})[0-9a-f]{33} (\S+) (.*)", lines[0]) if lines else None
    text = found[1] if found else "an unknown commit"
    text += NOTES.get(lines[1], "") if len(lines) > 1 else ""
    if folder.parent.name == "releases":  # On the LED Pi, the folder's name is its ID.
        text += f", ID {folder.name}"
    if found:
        text += f" ({found[2]}, {found[3]})"
    # A title can have characters that change what a terminal shows.
    return "".join(character if character.isprintable() else "?" for character in text)


def _read_lines(folder):
    try:
        text = (Path(folder) / VERSION_FILE).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return text.splitlines()


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    print(describe(sys.argv[1]))
