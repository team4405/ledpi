"""Says which Raspberry Pi this is, and if the strip's library knows it.

set_up_led_pi.sh runs this file on a new LED Pi, before it installs anything.
"""

import sys
from pathlib import Path

ABOUT_THE_BOARD = "/proc/device-tree"  # Where Linux on a Raspberry Pi describes it.

# The boards that rpi-ws281x 5.0.0 knows, by revision. This is the list in its lib/rpihw.c,
# without the ones that can't run a 64-bit system. A newer version may know more.
KNOWN_BOARDS = {
    # Raspberry Pi 4 Model B
    0xA03111, 0xB03111, 0xC03111,
    0xA03112, 0xB03112, 0xC03112,
    0xB03114, 0xC03114, 0xD03114,
    0xA03115, 0xB03115, 0xC03115, 0xD03115,
    # Raspberry Pi 400
    0xC03130, 0xC03131,
    # Compute Module 4
    0xA03140, 0xB03140, 0xC03140, 0xD03140,
    0xA03141, 0xB03141, 0xC03141, 0xD03141,
    # Raspberry Pi 3 and Compute Module 3
    0xA02082, 0xA02083, 0xA22082, 0xA22083, 0xA32082, 0xA020D3, 0xA020D4, 0x9020E0,
    0xA020A0, 0xA220A0, 0xA02100,
    # Raspberry Pi 2 Rev 1.2 and Zero 2 W
    0xA22042, 0x902120,
}


def is_known(folder=ABOUT_THE_BOARD):
    """True if the strip's library knows this board."""
    try:
        return _read_revision(Path(folder)) in KNOWN_BOARDS
    except OSError:
        return False


def explain_unknown_board(folder=ABOUT_THE_BOARD):
    """Return a message that names this board and says what to do."""
    return (
        f"rpi-ws281x 5.0.0 doesn't know this board ({_name_board(Path(folder))}), so it can't "
        "use the strip.\n"
        "It knows most versions of the Raspberry Pi 4 Model B, and it doesn't know the "
        "Raspberry Pi 5.\n"
        "Use another Raspberry Pi 4 Model B, or ask a mentor if a newer rpi-ws281x knows this one."
    )


def _read_revision(folder):
    return int.from_bytes((folder / "system" / "linux,revision").read_bytes(), "big")


def _name_board(folder):
    """Return a text such as "Raspberry Pi 4 Model B Rev 1.2, revision 0xd03112"."""
    try:
        model = (folder / "model").read_bytes().rstrip(b"\0").decode(errors="replace")
        revision = _read_revision(folder)
    except OSError:
        return "it doesn't look like a Raspberry Pi"
    return f"{model}, revision {revision:#x}"


if __name__ == "__main__":
    if not is_known(*sys.argv[1:]):
        sys.exit(explain_unknown_board(*sys.argv[1:]))
