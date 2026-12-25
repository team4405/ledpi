"""The error the engine raises for a student's mistake."""

from difflib import get_close_matches


class Mistake(ValueError):
    """A mistake in a season's files, in words a new student can follow."""

    def __init__(self, words, line=None):
        super().__init__(words)
        self.line = line  # Only needed if the code on that line wasn't running.


def did_you_mean(name, choices):
    """Return " Did you mean 'left'?" for the closest choice, or "" if none is close."""
    by_small_letters = {choice.lower(): choice for choice in choices}
    close = get_close_matches(str(name).lower(), by_small_letters, n=1)
    return f" Did you mean {by_small_letters[close[0]]!r}?" if close else ""
