"""Gets the colors for each moment, even when a pattern never ends."""

import json
import os
import signal
import subprocess
import sys
import threading
from pathlib import Path
from queue import Empty, SimpleQueue
from time import monotonic
from typing import NamedTuple

from engine import Engine
from engine.dimming import is_inside_limits
from led_pi.worker import OUT_OF_MEMORY

REPO = Path(__file__).resolve().parents[1]

# All of these are in seconds.

# How long the strip may still show the look before a change, such as the last mode. After
# that, a stand-in shows until the pattern has drawn its first frame.
LATE = 0.2

# How long a pattern may take for one frame. This is long, because the first frame also
# reads the pattern's file, and it may work something out just once.
LONGEST = 5

# The same, once the robot asks for another mode. The next pattern is waiting.
LONGEST_WHEN_OVER = 1

# How long the worker may take to start. A Raspberry Pi is busy just after it is turned on.
# frame_limit in led_pi/switch.sh has to be longer than this.
LONGEST_START = 30

# The time from one start of the worker to the next, at least. The second one is for a
# worker that ended before it was ready.
BETWEEN_STARTS = 1
BETWEEN_FAILED_STARTS = 5

# How long to wait for the worker to end after it was stopped. That takes no time, unless
# something that a pattern started got away and still holds on to the worker's answers.
LONGEST_STOP = 0.5

# The most characters in one line from the worker. A frame for the longest strip needs less
# than a twentieth of this. A longer line comes in parts, and none of them is an answer.
LONGEST_LINE = 1_000_000

# A pattern is slow if this many frames in a row each took longer than this.
SLOW_FRAMES = 10
SLOW = 0.1


class Request(NamedTuple):
    """What the strip should show."""

    mode: str | None
    alliance: str | None
    connected: bool


class Worker:
    """A Python of its own that draws the patterns. See led_pi/worker.py."""

    ENDED = object()  # Its last answer.
    NOT_YET = object()

    def __init__(self, folder, season, give_up):
        """Start it. This raises an OSError if the system can't, such as without memory."""
        self._answers = SimpleQueue()
        own_group = (
            {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
            if os.name == "nt"
            else {"start_new_session": True}
        )
        self._process = subprocess.Popen(
            # -S leaves out every package that is installed on this computer, because the
            # simulator and the check don't have them.
            [sys.executable, "-S", "-X", "utf8", "-m", "led_pi.worker"],
            cwd=REPO,
            env={**os.environ, "PYTHONPATH": str(REPO)},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",  # A pattern can write anything here, if it tries.
            **own_group,  # So Ctrl+C reaches only the LED Pi program, which stops this one.
        )
        self._reader = threading.Thread(target=self._read, daemon=True)
        try:
            self._reader.start()
        except RuntimeError as problem:  # Python's way to say that the system can't.
            self._process.kill()
            raise OSError(str(problem)) from None
        # Not the folder's own mode list and layout. They may have changed since the program
        # started, and the strip can't change its length.
        layout = [{"name": part["name"], "leds": part["leds"]} for part in season.layout]
        self.send(folder=str(folder), modes=season.modes, layout=layout, give_up=give_up)

    def _read(self):
        for line in iter(lambda: self._process.stdout.readline(LONGEST_LINE), ""):
            try:
                answer = json.loads(line)
            except (ValueError, RecursionError):
                answer = None
            self._answers.put(answer)
        self._answers.put(self.ENDED)

    def send(self, **request):
        try:
            self._process.stdin.write(json.dumps(request) + "\n")
            self._process.stdin.flush()
        except OSError:
            pass  # It has ended, and get_answer says so.

    def get_answer(self, seconds):
        """Return the next answer, or NOT_YET if there isn't one in this time.

        The answer can be anything. A pattern shares its Python with the engine, so a
        pattern that tries can answer in its place.
        """
        try:
            return self._answers.get(timeout=max(0, seconds))
        except Empty:
            return self.NOT_YET

    def stop(self):
        """Stop it, and everything that a pattern started. Return its exit code.

        On Windows, what a pattern started goes on. On Mac and Linux, so does a program that
        left the worker's group. The LED Pi program doesn't wait for either of them.
        """
        try:
            if os.name == "nt":
                self._process.kill()
            else:
                os.killpg(self._process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass  # It has already ended. A Mac says it as "not permitted".
        try:
            self._process.wait(LONGEST_STOP)
        except subprocess.TimeoutExpired:
            pass
        self._reader.join(LONGEST_STOP)
        if not self._reader.is_alive():  # Else closing this would wait for the reader.
            self._process.stdout.close()
        try:
            self._process.stdin.close()
        except OSError:
            pass  # There was still something to send.
        return self._process.returncode


class Drawer:
    """Draws with a worker, and never waits long for it.

    The worker runs the engine and the patterns. If a pattern never ends, or if it makes
    Python stop, the worker is replaced. Until the new one is ready, a second engine here
    draws a stand-in. It never runs a pattern. It shows the fallback in place of one.
    """

    def __init__(self, folder, season, log):
        self._folder = folder
        self._season = season
        self._leds = sum(part["leds"] for part in season.layout)
        self._log = log
        self._stand_in = Engine(season)
        self._wanted = None  # The newest Request, and when it changed.
        self._changed_at = 0
        self._shown = None  # The Request that the worker drew last, and its colors.
        self._colors = None
        self.has_drawn = False  # True after the first frame that isn't a stand-in.
        self._given_up = None  # The mode whose pattern made us replace the worker.
        self._start_worker()

    def draw(self, request, time, seconds):
        """Return the colors to show now. It waits for them, but never longer than seconds."""
        now = monotonic()
        end = now + seconds
        if request != self._wanted:
            self._wanted, self._changed_at = request, now
        if not self._worker and now >= self._start_at:
            self._start_worker()

        while self._worker:
            answer = self._ask(time, end)
            if answer is Worker.NOT_YET:
                self._check_time()
                break
            if self._take(answer):
                break

        if self._shown == request or (self._shown and now - self._changed_at < LATE):
            return self._colors
        return self._draw_stand_in(time)

    def close(self):
        if self._worker:
            self._worker.stop()

    def _start_worker(self):
        """Start a worker. If that fails, draw tries again later."""
        self._started_at = monotonic()
        self._ready = False
        self._asked = None  # The Request that the worker is drawing now, and since when.
        self._asked_at = 0
        self._number = 0  # The number of that Request. The answer has the same one.
        self._slow_frames = 0
        try:
            self._worker = Worker(self._folder, self._season, self._given_up)
        except OSError as problem:
            self._worker = None
            self._record_failed_start(problem)

    def _record_failed_start(self, problem):
        self._log.record(
            "The Python that draws the patterns didn't start. Trying again.\n"
            f"The system says: {problem}"
        )
        self._start_at = self._started_at + BETWEEN_FAILED_STARTS
        self._shown = None  # This can take long, and an old frame would stand still.

    def _ask(self, time, end):
        """Ask for a frame, unless the worker is still busy. Return the next answer."""
        if self._ready and not self._asked:
            extra = self._worker.get_answer(0)
            if extra is not Worker.NOT_YET:  # It has ended, or the last pattern sent more.
                return extra
            self._asked, self._asked_at = self._wanted, monotonic()
            self._number += 1
            self._worker.send(**self._asked._asdict(), time=time, number=self._number)
        return self._worker.get_answer(end - monotonic())

    def _take(self, answer):
        """Use an answer from the worker. Return True if there is nothing more to wait for."""
        if answer is Worker.ENDED:
            self._replace_worker(None)
            return True
        if not self._ready:
            self._ready = True
            return False
        if answer == OUT_OF_MEMORY:
            # The memory that a pattern keeps can run out while the next one is drawn.
            self._replace_worker(
                "used too much memory.\nLook for a list that keeps growing, in this pattern or in "
                "one that ran before it."
            )
            return True
        if not self._is_frame(answer):
            if isinstance(answer, dict) and answer.get("number") == self._number - 1:
                self._asked = None  # It comes from the pattern before this one.
            problem = "the strip can't show" if self._asked else "we didn't ask for"
            self._replace_worker(
                f"sent colors that {problem}.\n"
                "Look for a line that changes the engine. Use only the helpers to draw."
            )
            return True
        if answer["error"]:
            self._log.record(answer["error"])
        self._shown, self._colors = self._asked, answer["colors"]
        self.has_drawn = True
        self._asked = None
        self._check_if_slow(monotonic() - self._asked_at)
        return self._shown == self._wanted

    def _is_frame(self, answer):
        """True if we asked for this answer, and the strip may show it."""
        return (
            self._asked is not None
            and isinstance(answer, dict)
            and answer.keys() >= {"number", "colors", "error"}
            and answer["number"] == self._number
            and isinstance(answer["error"], str | None)
            and is_inside_limits(answer["colors"], self._leds)
        )

    def _check_if_slow(self, seconds):
        self._slow_frames = self._slow_frames + 1 if seconds > SLOW else 0
        if self._slow_frames == SLOW_FRAMES and (mode := self._find_mode(self._shown)):
            self._log.record(
                f"The {mode} pattern is slow.\n"
                f"It takes longer than {SLOW} seconds to draw one frame, so it moves in steps."
            )

    def _check_time(self):
        """Replace the worker if it is taking too long."""
        now = monotonic()
        if not self._ready:
            if now - self._started_at > LONGEST_START:
                self._replace_worker(None)
            return
        over = self._find_mode(self._asked) and self._asked.mode != self._wanted.mode
        if now - self._asked_at > (LONGEST_WHEN_OVER if over else LONGEST):
            self._replace_worker(
                "took too long.\nLook for a loop that never ends, such as while True, "
                "or a line that waits, such as sleep."
            )

    def _replace_worker(self, what_it_did):
        """Stop the worker, and record why. draw starts a new one.

        what_it_did: what the pattern did wrong. None if the worker ended by itself.
        """
        code = self._worker.stop()
        self._worker = None
        if not self._ready:  # No pattern has run yet, so it isn't a pattern's mistake.
            self._record_failed_start(f"exit code {code}")
            return
        if not what_it_did:
            what_it_did = "made Python stop.\nLook for a line that does this, such as os._exit."

        self._start_at = self._started_at + BETWEEN_STARTS
        self._given_up = self._find_mode(self._asked or self._shown)
        if not self._given_up:
            self._log.record("The Python that draws the patterns stopped. Starting it again.")
            return
        self._log.record(f"The {self._given_up} pattern {what_it_did}")
        if self._shown and self._shown.mode == self._given_up:
            self._shown = None  # Don't leave the last frame of a broken pattern on the strip.

    def _find_mode(self, request):
        """Return the mode if this request runs a student's pattern, or None."""
        if request and request.connected and request.mode in self._season.modes:
            return request.mode
        return None

    def _draw_stand_in(self, time):
        """Draw what the engine shows, with the fallback in place of a pattern."""
        if self._wanted.mode in self._season.modes:
            self._stand_in.give_up(self._wanted.mode)
        return self._stand_in.draw(**self._wanted._asdict(), time=time).colors
