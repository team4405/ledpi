"""One thing that is wrong with a season."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Problem:
    file: str  # Where to fix it, such as "season/patterns/aiming.py".
    line: int | None  # None if it isn't about one line.
    text: str  # What is wrong and what to do, in words a new student can follow.
    is_warning: bool = False  # True if the season is still safe to use.
