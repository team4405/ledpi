"""Lets the program finish its work when someone stops it."""

import signal

# Ctrl+C, the way that a service manager stops a program, the end of the terminal, and
# Ctrl+Break on Windows.
SIGNALS = ["SIGINT", "SIGTERM", "SIGHUP", "SIGBREAK"]


class Stopping:
    """True as soon as someone asks the program to stop."""

    def __init__(self):
        self._asked = False
        for name in SIGNALS:
            number = getattr(signal, name, None)
            # The command nohup makes a program ignore the end of its terminal. Keep that.
            if number and not (name == "SIGHUP" and signal.getsignal(number) == signal.SIG_IGN):
                signal.signal(number, self._ask)

    def _ask(self, *details):
        self._asked = True

    def __bool__(self):
        return self._asked
