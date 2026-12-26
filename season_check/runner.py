"""Runs a task from season_check/worker.py in a Python of its own.

A pattern can run forever, stop Python, print, or change something that another
pattern uses. In its own Python, it can't spoil the check or another pattern.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# The worker stops a pattern that takes too long, and can say which line was running. This
# much longer time is only for when that fails. It includes the check's own work, which
# takes long for a long strip on a slow computer.
LAST_RESORT_SECONDS = 180


class Stopped(Exception):
    """The task ended without an answer."""


class Stuck(Stopped):
    """The task took too long."""

    def __init__(self, where=""):
        super().__init__(where)
        self.where = where  # Python's list of the lines that were running.

    def find_line(self, path):
        """Return the line of this file that was running, or None."""
        found = re.search(rf'[\\/"]{re.escape(path.name)}", line (\d+)', self.where)
        return int(found[1]) if found else None


class OutOfMemory(Stopped):
    """The task used too much memory."""


def run(task, **request):
    """Return the task's answer. The task is a function in season_check/worker.py."""
    # The task also works in this folder, so a file it writes can't change another task.
    with tempfile.TemporaryDirectory(prefix="ledpi-", ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        (folder / "request.json").write_text(json.dumps({"task": task, **request}))
        try:
            subprocess.run(
                # -S leaves out every package that is installed on this computer, because
                # the LED Pi and the simulator don't have them.
                [sys.executable, "-S", "-X", "utf8", "-m", "season_check.worker"],
                cwd=folder,
                env={**os.environ, "PYTHONPATH": str(REPO), "PYTHONHASHSEED": "0"},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=LAST_RESORT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            raise Stuck() from None

        answer = folder / "answer.json"
        if answer.exists():
            answer = json.loads(answer.read_text())
            if "bug" in answer:
                raise RuntimeError(f"The check itself has a mistake.\n{answer['bug']}")
            if "out_of_memory" in answer:
                raise OutOfMemory()
            return answer
        stuck = folder / "stuck.txt"
        if stuck.exists() and (where := stuck.read_text(errors="replace")):
            raise Stuck(where)
        raise Stopped()
