"""Helpers for the tests of the LED Pi program. They run the real commands, as on a laptop."""

import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from time import monotonic

from tests.seasons import write_season, write_settings

REPO = Path(__file__).parents[1]
LAYOUT = [{"name": "ring", "leds": 3}, {"name": "side", "leds": 5}]
DRAW = "def draw(strip, alliance, time):\n"
ALLIANCE = f"{DRAW}    strip.fill(alliance.color)\n"
GREEN = f"{DRAW}    strip.fill((0, 255, 0))\n"

# The most that a test waits for one thing. The things take a second or two. The rest is
# for a busy computer.
SECONDS = 30


def free_port():
    with socket.create_server(("127.0.0.1", 0)) as server:
        return server.getsockname()[1]


class Command:
    """One of our commands, running in the background. It keeps every line that it prints."""

    def __init__(self, test, *arguments, python=sys.executable, **env):
        self.lines = []
        self._changed = threading.Condition()
        self._test = test
        self._process = subprocess.Popen(
            [str(python), "-u", *map(str, arguments)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            env={**os.environ, **env},
        )
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()
        test.addCleanup(self.kill)

    def _read(self):
        for line in self._process.stdout:
            with self._changed:
                self.lines.append(line.rstrip("\n"))
                self._changed.notify_all()
        with self._changed:
            self._changed.notify_all()

    def wait_for(self, what, find, seconds=SECONDS):
        """Wait until find(lines) returns something true, and return it."""
        end = monotonic() + seconds
        with self._changed:
            while not (found := find(self.lines)):
                left = end - monotonic()
                if left <= 0 or not self._reader.is_alive():
                    last = "\n".join(self.lines[-15:])
                    self._test.fail(f"Never saw {what}. The command's last lines:\n{last}")
                self._changed.wait(min(left, 0.5))
        return found

    def wait_for_text(self, text):
        self.wait_for(repr(text), lambda lines: any(text in line for line in lines))

    def count(self, text):
        return sum(text in line for line in self.lines)

    def type(self, text):
        self._process.stdin.write(f"{text}\n")
        self._process.stdin.flush()

    def signal(self, number):
        self._process.send_signal(number)

    def stop(self):
        """Stop it as a service manager does. Windows can only end it at once."""
        self._process.terminate()
        return self.wait_until_stopped()

    def wait_until_stopped(self):
        """Wait until the command ends by itself, and return its exit code."""
        code = self._process.wait(timeout=SECONDS)
        self._reader.join(timeout=SECONDS)
        return code

    def kill(self):
        """Stop it at once, as when the robot loses its computer. Safe to do twice."""
        self._process.kill()
        self._process.wait(timeout=SECONDS)
        self._reader.join(timeout=SECONDS)
        self._process.stdin.close()
        self._process.stdout.close()


class Leds(Command):
    """The LED Pi program, with a pretend strip."""

    def frames(self):
        return [colors for line in self.lines if (colors := read_frame(line))]

    def wait_for_color(self, *color):
        """Wait until the newest frame has this color on the whole strip."""
        self.wait_for(color, lambda lines: self.frames()[-1:] == [{color}])

    def wait_for_no_connection(self):
        """Wait for a change in a whole strip of white. It starts at what is printed next."""
        start = len(self.lines)

        def pulses(lines):
            frames = [tuple(colors) for line in lines[start:] if (colors := read_frame(line))]
            return len(set(frames[-3:])) == 3 and all(map(is_white, frames[-3:]))

        self.wait_for("the no connection pattern", pulses)


def is_white(colors):
    """True if the whole strip has one color, and it is a shade of white."""
    return len(colors) == 1 and len(set(colors[0])) == 1


def read_frame(line):
    """Return the set of colors in a line from the pretend strip, or None for another line."""
    if not line.startswith("Strip: "):
        return None
    return {tuple(bytes.fromhex(color)) for color in re.findall(r"\d+x([0-9a-f]{6})", line)}


class LedPiTest(unittest.TestCase):
    """Runs the commands in a copy of the repo, with a small season."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name) / "ledpi"
        no_cache = shutil.ignore_patterns("__pycache__")
        for name in ["engine", "led_pi"]:
            shutil.copytree(REPO / name, self.repo / name, ignore=no_cache)
        for name in ["run_leds.py", "pretend_robot.py"]:
            shutil.copy(REPO / name, self.repo)
        self.season = self.repo / "season"
        self.season.mkdir()
        self.port = free_port()

    def write_patterns(self, **patterns):
        """Write a season with these patterns, such as READY="def draw..."."""
        write_season(self.season, LAYOUT, patterns)

    def write_settings(self, **changes):
        """Write the season's settings, with this test's own robot. changes: other values."""
        write_settings(self.season, **{"ROBOT_ADDRESS": self.address, **changes})

    @property
    def address(self):
        return f"127.0.0.1:{self.port}"

    def start_leds(self, *options):
        """Start the program. Without options, it connects to this test's own robot."""
        options = options or ["--robot", self.address]
        return Leds(self, self.repo / "run_leds.py", "--pretend-strip", *options)

    def start_leds_with(self, python):
        """Start the program, but it starts this Python to draw the patterns."""
        file = str(self.repo / "run_leds.py")
        code = (
            "import runpy, sys\n"
            f"sys.executable = {str(python)!r}\n"
            f"sys.path[0] = {str(self.repo)!r}\n"
            f"sys.argv = [{file!r}, '--pretend-strip', '--robot', {self.address!r}]\n"
            f"runpy.run_path({file!r}, run_name='__main__')\n"
        )
        return Leds(self, "-c", code)

    def start_robot(self):
        return Command(self, self.repo / "pretend_robot.py", "--port", self.port)

    def start_leds_for_real(self, *options, **env):
        """Start the program as on the LED Pi, with a pretend library for the real strip."""
        library = REPO / "tests" / "pretend_library"
        return Command(self, self.repo / "run_leds.py", *options, PYTHONPATH=str(library), **env)
