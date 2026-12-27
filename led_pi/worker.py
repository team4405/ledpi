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


# The last answer if there is no memory left. It isn't an exit code, because a pattern can end
# Python with any of those. The line is ready from the start, so it needs no more memory.
OUT_OF_MEMORY = {"out_of_memory": True}
OUT_OF_MEMORY_LINE = json.dumps(OUT_OF_MEMORY).encode() + b"\n"

# The most memory for this Python, in bytes. A quarter of the smallest Raspberry Pi 4, which
# has 1 GB. The engine and the sample season need less than a tenth of this.
MOST_MEMORY = 256 * 1024 * 1024


def limit_memory(most=MOST_MEMORY):
    """Make Python raise a MemoryError in time. Only Linux can do this, as on the LED Pi."""
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_DATA, (most, most))


def end_without_memory(answers):
    """Say that there is no memory left, and end this Python.

    A pattern keeps its memory after a crash. A new Python starts with none in use.

    answers: the number of the file for the answers.
    """
    try:
        os.write(answers, OUT_OF_MEMORY_LINE)
    finally:
        os._exit(1)


def take_over(number, mode):
    """Keep one of Python's own files for us, and give the patterns an empty one.

    So a pattern that prints, or that asks for something to be typed, can't get in between.
    """
    ours = os.fdopen(os.dup(number), mode, encoding="utf-8")
    nothing = os.open(os.devnull, os.O_RDWR)
    os.dup2(nothing, number)
    os.close(nothing)
    return ours


def read_all(requests, queue, answers):
    try:
        for line in requests:
            queue.put(json.loads(line))
    except MemoryError:
        end_without_memory(answers)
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
    threading.Thread(target=read_all, args=(requests, queue, answers.fileno()), daemon=True).start()
    site.setquit()  # Without packages, Python leaves out exit(). A pattern may try it.
    answer(ready=True)
    take_over(2, "w")  # Until here, Python can say why it didn't start.
    try:
        while True:
            request = queue.get()
            number = request.pop("number")
            frame = engine.draw(**request)
            if frame.out_of_memory:
                break
            answer(number=number, colors=frame.colors, error=frame.error)
    except MemoryError:  # There wasn't even enough to explain the crash, or to answer.
        pass
    end_without_memory(answers.fileno())


if __name__ == "__main__":
    main()
