"""Finds a pattern that needs more memory than the LED Pi has for it."""

import sys
import tracemalloc

from led_pi.worker import MOST_MEMORY, limit_memory

if sys.platform == "darwin":
    import resource

# Without Linux, this counts what the first frame needs, with everything that the file keeps
# when it starts. It counts only what Python asks for, without Python itself, so it stops a
# little earlier than the LED Pi. It makes Python many times slower, so it ends after that.
TOO_MUCH_AT_ONCE = 0.9 * MOST_MEMORY

# What the check itself keeps for each LED, at most, while it draws the longest look.
ROOM_FOR_LED = 30_000


class Memory:
    """Watches how much memory this Python uses, from when it is made.

    Linux stops a pattern with a MemoryError, as on the LED Pi. A Mac can only say how much
    was in use, so it misses memory that a pattern takes later and never fills. Windows finds
    only what the first frame needs.
    """

    def __init__(self, leds):
        self._most = MOST_MEMORY + ROOM_FOR_LED * leds
        limit_memory(self._most)
        if sys.platform != "linux":
            tracemalloc.start()

    def is_too_much(self):
        """Ask this after each frame."""
        if tracemalloc.is_tracing():
            _, most = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            if most > TOO_MUCH_AT_ONCE:
                return True
        if sys.platform == "darwin":
            return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss > self._most
        return False
