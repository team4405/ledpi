"""Draws the patterns in a Python of its own. led_pi/drawer.py starts it.

A pattern can run forever, stop Python or use up the memory. Here it can't stop the LED Pi
program.

Each line it reads and each line it writes is one JSON object. The first line it reads
says which season to use. After that, it answers each request with one frame.
"""

import json
import os
import signal
import site
import sys
import threading
from queue import SimpleQueue

from engine import Engine, Season, load_pattern


# The exit code that means a pattern used too much memory.
OUT_OF_MEMORY = 3

# The most memory for this Python, in bytes. A quarter of the smallest Raspberry Pi 4, which
# has 1 GB. The engine and the sample season need less than a tenth of this.
MOST_MEMORY = 256 * 1024 * 1024


def limit_memory(most=MOST_MEMORY):
    """Make Python raise a MemoryError in time. Only Linux can do this, as on the LED Pi."""
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_DATA, (most, most))


def draw(engine, request):
    """Return the engine's frame. End this Python if there is no memory left.

    A pattern keeps its memory after a crash. A new Python starts with none in use.
    """
    try:
        frame = engine.draw(**request)
    except MemoryError:  # There wasn't even enough to explain the crash.
        os._exit(OUT_OF_MEMORY)
    if frame.out_of_memory:
        os._exit(OUT_OF_MEMORY)
    return frame


def take_over(number, mode):
    """Keep one of Python's own files for us, and give the patterns an empty one.

    So a pattern that prints, or that asks for something to be typed, can't get in between.
    """
    ours = os.fdopen(os.dup(number), mode, encoding="utf-8")
    nothing = os.open(os.devnull, os.O_RDWR)
    os.dup2(nothing, number)
    os.close(nothing)
    return ours


def read_all(requests, queue):
    for line in requests:
        queue.put(json.loads(line))
    # The LED Pi program has ended, so stop too, even inside a pattern. This also stops
    # everything that a pattern started, but not on Windows.
    if hasattr(os, "killpg"):
        os.killpg(0, signal.SIGKILL)
    os._exit(0)


def main():
    limit_memory()
    requests, answers = take_over(0, "r"), take_over(1, "w")
    if hasattr(os, "register_at_fork"):
        # A copy of this Python, which a pattern can make, must not answer for us.
        os.register_at_fork(after_in_child=lambda: os.close(answers.fileno()))

    def answer(**values):
        answers.write(json.dumps(values) + "\n")
        answers.flush()

    start = json.loads(requests.readline())
    modes = start["modes"]
    patterns = {mode: load_pattern(start["folder"], mode) for mode in modes}
    engine = Engine(Season(modes, start["layout"], patterns))
    if start["give_up"] is not None:
        engine.give_up(start["give_up"])

    queue = SimpleQueue()
    threading.Thread(target=read_all, args=(requests, queue), daemon=True).start()
    site.setquit()  # Without packages, Python leaves out exit(). A pattern may try it.
    answer(ready=True)
    take_over(2, "w")  # Until here, Python can say why it didn't start.
    while True:
        request = queue.get()
        number = request.pop("number")
        frame = draw(engine, request)
        answer(number=number, colors=frame.colors, error=frame.error)


if __name__ == "__main__":
    main()
