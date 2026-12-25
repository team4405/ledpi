"""One thing that is wrong with a season."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Problem:
    file: str  # Where to fix it, such as "season/patterns/aiming.py".
    line: int | None  # None if it isn't about one line.
    text: str  # What is wrong and what to do, in words a new student can follow.
    is_warning: bool = False  # True if the season is still safe to use.


def show(name, number, problem):
    """Print one problem, with the file and the line first."""
    line = f", line {problem.line}" if problem.line else ""
    text = problem.text.replace("\n", "\n    ")
    print(f"\n{name} {number}: {problem.file}{line}\n    {text}")
