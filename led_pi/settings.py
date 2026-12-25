"""Reads season/settings.py."""

import re
from dataclasses import dataclass
from pathlib import Path

from engine import Mistake
from engine.explain import explain
from engine.season import run_file

ROBOT_PORT = 5810  # The port that every NetworkTables 4 server uses.


# What the real strip's library can use.
DATA_PINS = (12, 18, 21)
CHIPS = ("WS2811", "WS2812", "SK6812", "SK6812W")


@dataclass(frozen=True)
class Settings:
    robot: tuple  # The robot's address and port.
    data_pin: int
    chip: str
    color_order: str


def load_settings(folder):
    """Read the settings from a season's folder. Raise a Mistake that lists every wrong one."""
    path = Path(folder) / "settings.py"
    try:
        return _check(run_file(path))
    except (Exception, SystemExit) as problem:
        raise Mistake(explain(problem, path, "The settings file")) from None


def read_address(text):
    """Return the address and the port in a text such as "10.44.5.2" or "127.0.0.1:5810"."""
    found = re.fullmatch(r"([A-Za-z0-9.-]+)(?::(\d{1,5}))?", text)
    if not found or not 0 < int(found[2] or ROBOT_PORT) < 65536:
        raise ValueError
    return found[1], int(found[2] or ROBOT_PORT)


def _check(names):
    address, pin, chip, order = [
        names.get(name) for name in ("ROBOT_ADDRESS", "DATA_PIN", "CHIP", "COLOR_ORDER")
    ]
    mistakes = []
    robot = None
    try:
        robot = read_address(address)
    except (TypeError, ValueError):
        mistakes.append('ROBOT_ADDRESS must be an address in quotes, such as "10.44.5.2".')
    if type(pin) is not int or pin not in DATA_PINS:
        mistakes.append("DATA_PIN must be 12, 18 or 21. The LED Pi can't use another pin for this.")
    if chip not in CHIPS:
        mistakes.append(f"CHIP must be one of these, in quotes: {', '.join(CHIPS)}.")
    if not isinstance(order, str) or sorted(order) != ["B", "G", "R"]:
        mistakes.append('COLOR_ORDER must be the letters R, G and B in quotes, such as "GRB".')
    if mistakes:
        raise Mistake("\n".join(mistakes))
    return Settings(robot, pin, chip, order)
