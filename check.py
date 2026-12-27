"""Says whether the season in this copy of the repo is safe to use, without internet.

Mac:      python3 check.py
Windows:  py check.py

It draws every pattern for both alliances and for an unknown one, and lists every
problem it finds. The same command runs on every pull request. It has nothing to install.
"""

import argparse
import sys

from led_pi.needs import check_python

check_python()

import os
import secrets
import traceback
from dataclasses import replace
from pathlib import Path

from season_check import check_season, show

SEASON = Path(__file__).resolve().parent / "season"


def count(items, word):
    return f"{len(items)} {word}{'' if len(items) == 1 else 's'}"


def take_apart(text):
    """Return the text without ##[, which GitHub's page with the log reads as a command."""
    return text.replace("##[", "## [")


def show_error(*error):
    """Print an error that ends this command. It can have text from a season in it."""
    print(take_apart("".join(traceback.format_exception(*error))))


def mark_on_github(problem):
    """Print the command that makes GitHub show a problem at its line in a pull request."""

    def escape(text, more=""):
        for character in "%\r\n" + more:
            text = text.replace(character, f"%{ord(character):02X}")
        return text

    level = "warning" if problem.is_warning else "error"
    line = f",line={problem.line}" if problem.line else ""
    file = escape(problem.file, more=":,")
    print(f"::{level} file={file}{line},title=Season check::{escape(take_apart(problem.text))}")


def main():
    argparse.ArgumentParser(description="Says whether the season is safe to use.").parse_args()
    # A Windows terminal can't show every character that can be in a pattern.
    sys.stdout.reconfigure(errors="replace")

    on_github = os.environ.get("GITHUB_ACTIONS") == "true"
    print("Checking the season. This takes a few seconds.", flush=True)
    if on_github:
        # Text from a season can look like a command to GitHub. So turn commands off, until
        # this word turns them on again. After an error they stay off, but only in this step.
        word = secrets.token_hex(16)
        print(f"::stop-commands::{word}", flush=True)
        sys.excepthook = show_error
    try:
        found = check_season(SEASON)
    except KeyboardInterrupt:
        sys.exit("\nThe check was stopped, so it doesn't say if the season is safe.")

    warnings = [problem for problem in found if problem.is_warning]
    problems = [problem for problem in found if not problem.is_warning]
    for name, group in [("Warning", warnings), ("Problem", problems)]:
        for number, problem in enumerate(group, start=1):
            if on_github:
                file, text = take_apart(problem.file), take_apart(problem.text)
                problem = replace(problem, file=file, text=text)
            show(name, number, problem)

    if on_github:
        print(f"::{word}::\n")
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
