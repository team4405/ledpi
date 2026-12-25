"""Runs the LEDs. This is the program on the LED Pi, and it also runs on a laptop.

On the LED Pi:   it starts by itself. docs/set-up-led-pi.md says how to set that up.
On a laptop:     python run_leds.py --pretend-strip --robot 127.0.0.1

It asks the robot for the mode, draws that mode's pattern and shows it on the strip.
pretend_robot.py can stand in for the robot. To stop the program, press Ctrl+C.
"""

import argparse
import os
import sys
from pathlib import Path

# Without this, root would own the __pycache__ folders, and then nobody else could replace
# this copy of the repo.
if hasattr(os, "geteuid") and os.geteuid() == 0:
    sys.dont_write_bytecode = True

from led_pi.needs import check_needs

check_needs()

from led_pi.log import Log
from led_pi.program import follow_robot, show_section_test
from led_pi.robot import Robot
from led_pi.root import stop_being_root
from led_pi.settings import read_address
from led_pi.start import load_or_stop
from led_pi.stopping import Stopping
from led_pi.version import describe, is_marked

SEASON = Path(__file__).resolve().parent / "season"


def read_robot_option(text):
    try:
        return read_address(text)
    except ValueError:
        raise argparse.ArgumentTypeError("Give an address, such as 127.0.0.1.") from None


def make_strip(layout, settings, pretend):
    if pretend:
        from led_pi.pretend_strip import PretendStrip

        return PretendStrip(layout)
    from led_pi.real_strip import RealStrip, StripProblem

    try:
        return RealStrip(layout, settings)
    except StripProblem as problem:
        sys.exit(f"The LEDs can't start.\n{problem}")


def main():
    parser = argparse.ArgumentParser(description="Shows the robot's mode on the strip.")
    parser.add_argument(
        "--pretend-strip", action="store_true", help="draw the strip in the terminal"
    )
    parser.add_argument(
        "--robot",
        type=read_robot_option,
        metavar="ADDRESS",
        help="use this address in place of the one in season/settings.py",
    )
    parser.add_argument(
        "--section-test", action="store_true", help="show each section in its own color"
    )
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")  # A pattern can have characters this can't show.

    season, settings = load_or_stop(SEASON)
    log = Log()
    if is_marked(SEASON.parent):  # A copy of the repo on a laptop isn't.
        log.say(f"Version: {describe(SEASON.parent)}")
    stopping = Stopping()
    strip = make_strip(season.layout, settings, options.pretend_strip)
    stop_being_root(SEASON.parent)  # Before any pattern runs, and before we use the network.
    if options.section_test:
        log.say("Showing the section test. To stop, press Ctrl+C.")
        show_section_test(season, strip, stopping)
    else:
        address, port = options.robot or settings.robot
        log.say(f"Looking for the robot at {address}. To stop, press Ctrl+C.")
        robot = Robot(address, port)
        follow_robot(SEASON, season, robot, strip, log, stopping)
        robot.close()
    log.say("The LEDs have stopped.")


if __name__ == "__main__":
    main()
