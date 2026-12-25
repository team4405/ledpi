"""Says whether the season in this copy of the repo is safe to use, without internet.

Mac:      python3 check.py
Windows:  py check.py

It draws every pattern for both alliances and for an unknown one, and lists every
problem it finds. The same command runs on every pull request. It has nothing to install.
"""

import argparse
import sys

# The oldest Python that can run the engine.
OLDEST_PYTHON = (3, 10)

if sys.version_info < OLDEST_PYTHON:
    sys.exit(
        "The check needs Python {}.{} or newer. This is Python {}.{}.\n"
        "Get a newer one from https://www.python.org/downloads/ and try again.".format(
            *OLDEST_PYTHON, *sys.version_info[:2]
        )
    )

import os
from pathlib import Path

from season_check import check_season

SEASON = Path(__file__).resolve().parent / "season"


def count(items, word):
    return f"{len(items)} {word}{'' if len(items) == 1 else 's'}"


def show(name, number, problem):
    """Print one problem, with the file and the line first."""
    line = f", line {problem.line}" if problem.line else ""
    text = problem.text.replace("\n", "\n    ")
    print(f"\n{name} {number}: {problem.file}{line}\n    {text}")


def mark_on_github(problem):
    """Print the command that makes GitHub show a problem at its line in a pull request."""

    def escape(text, more=""):
        for character in "%\r\n" + more:
            text = text.replace(character, f"%{ord(character):02X}")
        return text

    level = "warning" if problem.is_warning else "error"
    line = f",line={problem.line}" if problem.line else ""
    file = escape(problem.file, more=":,")
    print(f"::{level} file={file}{line},title=Season check::{escape(problem.text)}")


def main():
    argparse.ArgumentParser(description="Says whether the season is safe to use.").parse_args()
    # A Windows terminal can't show every character that can be in a pattern.
    sys.stdout.reconfigure(errors="replace")

    print("Checking the season. This takes a few seconds.", flush=True)
    try:
        found = check_season(SEASON)
    except KeyboardInterrupt:
        sys.exit("\nThe check was stopped, so it doesn't say if the season is safe.")

    warnings = [problem for problem in found if problem.is_warning]
    problems = [problem for problem in found if not problem.is_warning]
    for name, group in [("Warning", warnings), ("Problem", problems)]:
        for number, problem in enumerate(group, start=1):
            show(name, number, problem)

    if os.environ.get("GITHUB_ACTIONS") == "true":
        print()
        for problem in problems + warnings:
            mark_on_github(problem)

    if problems:
        print(
            f"\nThe season isn't safe to use. It has {count(problems, 'problem')}. "
            "Fix them, then run this command again."
        )
        return 1
    print(f"\nThe season is safe to use. It has {count(warnings, 'warning')}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
