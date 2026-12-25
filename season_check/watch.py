"""Stops a pattern that takes too long, and says which lines were running."""

import faulthandler
import os
import sys
import threading
from time import monotonic, sleep
from traceback import walk_stack

# How long a pattern may take to draw one of its seconds. That normally takes much less
# than a tenth of this.
LONGEST_SECOND = 3

# The same for everything it draws. A pattern that needs more is too slow for the LED Pi.
LONGEST = 60


class Watch:
    """Measures only the time inside "with watch:".

    If that is too long, it writes the lines that were running to a file, as Python does,
    and ends this Python.
    """

    def __init__(self, file):
        self._file = file
        self._second = self._all = 0  # How long the pattern took until now.
        self._started = self._stop_at = None  # None while the pattern isn't running.
        threading.Thread(target=self._wait, daemon=True).start()

    def next_second(self):
        self._second = 0

    def __enter__(self):
        left = min(LONGEST_SECOND - self._second, LONGEST - self._all)
        self._started = monotonic()
        self._stop_at = self._started + left

    def __exit__(self, *problem):
        self._stop_at = None
        took = monotonic() - self._started
        self._second += took
        self._all += took

    def _wait(self):
        while True:
            # This thread can't run while the pattern is inside one long step of Python's
            # own code, such as sum(range(10**13)). Then this isn't called again in time,
            # and Python writes the lines and stops by itself.
            faulthandler.dump_traceback_later(LONGEST_SECOND, exit=True, file=self._file)
            sleep(0.1)
            stop_at = self._stop_at
            if stop_at and monotonic() > stop_at:
                frame = sys._current_frames()[threading.main_thread().ident]
                for place, line in walk_stack(frame):  # The innermost comes first.
                    print(f'File "{place.f_code.co_filename}", line {line}', file=self._file)
                self._file.flush()
                os._exit(1)
