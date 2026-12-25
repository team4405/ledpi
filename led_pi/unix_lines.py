"""Gives text Unix line endings, as Git does for this repo.

Windows, Git and an upload on GitHub's website can all change them. The LED Pi's scripts need
the Unix ones, and each version gets its ID from its bytes. So a deploy uses this before it
compares or sends a file, and set_up_led_pi.sh uses it on every file that it copies.

It is also a command:   python3 unix_lines.py FOLDER
"""

import sys
from pathlib import Path


def use_unix_lines(data):
    """Return the same bytes with Unix line endings. Leave them alone if they aren't text."""
    return data if b"\0" in data[:8000] else data.replace(b"\r\n", b"\n")


if __name__ == "__main__":
    for path in Path(sys.argv[1]).rglob("*"):
        if path.is_file() and not path.is_symlink():
            data = path.read_bytes()
            if (changed := use_unix_lines(data)) != data:
                path.write_bytes(changed)
