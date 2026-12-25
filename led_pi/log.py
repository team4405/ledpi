"""Records what happens, by printing it. On the LED Pi, the system's own log can keep that."""

import sys
from collections import Counter


class Log:
    """The LED Pi runs for hours, and the same pattern can crash each time its mode comes back.

    So a problem is printed the first time, the 10th time, the 100th time and so on.
    """

    def __init__(self):
        self._counts = Counter()

    def record(self, problem):
        """Print a problem. Its first line says what it is, so the other lines may change."""
        name = problem.partition("\n")[0]
        self._counts[name] += 1
        count = self._counts[name]
        if count == 1:
            self.say(problem)
        elif str(count).strip("0") == "1":  # 10, 100, 1000 and so on.
            self.say(f"{problem}\nThis has now happened {count} times.")

    def say(self, text):
        """Print something that isn't a problem."""
        if sys.stdout.isatty():
            text = f"\x1b[J{text}"  # Clears the drawing of the pretend strip.
        try:
            print(text, flush=True)
        except OSError:
            pass  # The terminal is gone. The strip matters more than the log.
