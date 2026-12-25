"""Makes the Java file with the mode list, for the robot code.

Mac:      python3 make_java.py
Windows:  py make_java.py

Run it after you change season/modes.py. Then copy java/leds/LedMode.java into the robot
code. It has nothing to install, and it doesn't need internet.
"""

import argparse
import sys

from led_pi.needs import check_python

check_python()

from pathlib import Path

from led_pi.mode_list import find_version
from season_check import read_mode_list, show
from season_check.java_file import JAVA_FILE, make_java

REPO = Path(__file__).resolve().parent


def main():
    argparse.ArgumentParser(description="Makes the Java file with the mode list.").parse_args()
    # A Windows terminal can't show every character that can be in a mode's name.
    sys.stdout.reconfigure(errors="replace")

    modes, problems = read_mode_list(REPO / "season")
    if problems:
        for number, problem in enumerate(problems, start=1):
            show("Problem", number, problem)
        print("\nThe Java file wasn't changed. Fix the mode list, then run this command again.")
        return 1
    path = REPO / JAVA_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(make_java(modes), encoding="utf-8", newline="\n")
    print(f"{JAVA_FILE} now matches season/modes.py. Its version is {find_version(modes)}.")
    print("Copy that file into the robot code.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
