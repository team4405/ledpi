"""Reads the files that the LED Pi program needs before it can start.

run_leds.py does this each time it starts, and set_up_led_pi.sh does it before it installs
anything. So both find the same mistakes, and say the same about them.
"""

import sys

from engine import Mistake, load_season
from led_pi.settings import load_settings


def load_or_stop(folder):
    """Return the season and its settings. Stop with a message if there is a mistake in them."""
    try:
        return load_season(folder), load_settings(folder)
    except Mistake as mistake:
        sys.exit(f"The LEDs can't start.\n{mistake}")
