"""Tells the system of the LED Pi that the program has started.

ledpi.service waits for this. So a deploy knows if the new version works.
"""

import os
import socket


class Ready:
    def __init__(self, log):
        self._log = log
        # Take it away from the patterns, because it isn't theirs. A laptop doesn't have it.
        self._address = os.environ.pop("NOTIFY_SOCKET", None)

    def say(self):
        """Tell the system. This does nothing the second time, or on a laptop."""
        address, self._address = self._address, None
        if not address:
            return
        if address.startswith("@"):  # Linux's way to write an address that isn't a file.
            address = "\0" + address[1:]
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as system:
                system.sendto(b"READY=1", address)
        except OSError as problem:
            self._log.say(f"The system didn't hear that the program has started: {problem}")
