"""Says which Raspberry Pi this is, for when the strip's library doesn't know it."""

from pathlib import Path

ABOUT_THE_BOARD = "/proc/device-tree"  # Where Linux on a Raspberry Pi describes it.


def explain_unknown_board(folder=ABOUT_THE_BOARD):
    """Return a message that names this board and says what to do."""
    return (
        f"rpi-ws281x 5.0.0 doesn't know this board ({_name_board(Path(folder))}), so it can't "
        "use the strip.\n"
        "It knows most versions of the Raspberry Pi 4 Model B, and it doesn't know the "
        "Raspberry Pi 5.\n"
        "Use another Raspberry Pi 4 Model B, or ask a mentor if a newer rpi-ws281x knows this one."
    )


def _name_board(folder):
    """Return a text such as "Raspberry Pi 4 Model B Rev 1.2, revision 0xd03112"."""
    try:
        model = (folder / "model").read_bytes().rstrip(b"\0").decode(errors="replace")
        revision = int.from_bytes((folder / "system" / "linux,revision").read_bytes(), "big")
    except OSError:
        return "it doesn't look like a Raspberry Pi"
    return f"{model}, revision {revision:#x}"
