"""Tests for the LED Pi program. A pretend robot sends it real NetworkTables messages.

Each test checks what a pretend strip shows. Colors are half of what the pattern asks for,
because of the brightness limit.
"""

import os
import signal
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from time import monotonic, sleep
from unittest import mock

from led_pi.board import explain_unknown_board
from led_pi.program import Connection
from led_pi.robot import Message
from led_pi.root import stop_being_root
from tests.leds import ALLIANCE, DRAW, GREEN, LAYOUT, REPO, SECONDS, Command, LedPiTest, Leds

RED, BLUE = (127, 0, 0), (0, 0, 127)
UNKNOWN_ALLIANCE = (32, 32, 32)
PURPLE_AND_YELLOW = {(64, 0, 127), (127, 100, 0)}  # The unknown mode.


class RobotTest(LedPiTest):
    def test_the_strip_follows_the_mode_and_the_alliance(self):
        self.write_patterns(TELEOP=ALLIANCE, READY=GREEN)
        leds, robot = self.start_leds(), self.start_robot()

        robot.type("TELEOP")
        leds.wait_for_color(*UNKNOWN_ALLIANCE)
        robot.type("red")
        leds.wait_for_color(*RED)
        robot.type("blue")
        leds.wait_for_color(*BLUE)
        robot.type("unknown")
        leds.wait_for_color(*UNKNOWN_ALLIANCE)
        robot.type("2")  # The number in the robot's list, for READY.
        leds.wait_for_color(0, 127, 0)

    def test_no_connection_shows_until_the_robot_sends_a_mode(self):
        self.write_patterns(READY=GREEN)
        leds = self.start_leds()
        leds.wait_for_no_connection()  # There is no robot yet.

        robot = self.start_robot()
        leds.wait_for_text("Connected to the robot")
        robot.type("red")
        leds.wait_for_no_connection()  # The robot is there, but it hasn't sent a mode.

        robot.type("READY")
        leds.wait_for_color(0, 127, 0)

    def test_no_connection_shows_when_the_robot_goes_away_and_then_it_connects_again(self):
        self.write_patterns(READY=GREEN)
        leds, robot = self.start_leds(), self.start_robot()
        robot.type("READY")
        leds.wait_for_color(0, 127, 0)

        for _ in range(2):
            robot.kill()
            leds.wait_for_no_connection()

            robot = self.start_robot()
            leds.wait_for_no_connection()  # The old mode doesn't come back by itself.
            robot.type("READY")  # The same mode as before.
            leds.wait_for_color(0, 127, 0)

    @unittest.skipUnless(hasattr(signal, "SIGSTOP"), "Windows can't freeze a program.")
    def test_no_connection_shows_when_the_robot_goes_silent(self):
        self.write_patterns(READY=GREEN)
        leds, robot = self.start_leds(), self.start_robot()
        robot.type("READY")
        leds.wait_for_color(0, 127, 0)

        # Nothing closes the connection, as when the network fails.
        robot.signal(signal.SIGSTOP)
        leds.wait_for_no_connection()

        robot.signal(signal.SIGCONT)
        leds.wait_for_color(0, 127, 0)

    def test_the_strip_shows_a_mode_that_is_not_in_the_mode_list(self):
        self.write_patterns(READY=GREEN)
        leds, robot = self.start_leds(), self.start_robot()

        robot.type("REDY")

        leds.wait_for("the unknown mode", lambda lines: PURPLE_AND_YELLOW in leds.frames())

    def test_a_robot_with_the_same_mode_list_gets_no_warning(self):
        self.write_patterns(READY=GREEN)
        leds, robot = self.start_leds(), self.start_robot()

        leds.wait_for_text("The robot has the same mode list.")
        robot.type("READY")
        leds.wait_for_color(0, 127, 0)
        self.assertEqual(leds.count("Warning"), 0)

    def test_a_robot_with_an_old_mode_list_gets_a_warning_and_the_modes_still_show(self):
        self.write_patterns(TELEOP=ALLIANCE, AIMING=ALLIANCE)
        robot = self.start_robot()
        robot.wait_for_text("The pretend robot is running.")
        # AIMING has a new name, and the robot doesn't know that.
        self.write_patterns(TELEOP=ALLIANCE, READY=GREEN)
        leds = self.start_leds()

        leds.wait_for_text("Warning: the robot has another mode list.")
        robot.type("TELEOP")
        robot.type("red")
        leds.wait_for_color(*RED)
        robot.type("AIMING")
        leds.wait_for("the unknown mode", lambda lines: PURPLE_AND_YELLOW in leds.frames())
        robot.type("READY")
        leds.wait_for_color(0, 127, 0)
        self.assertEqual(leds.count("Warning"), 1)

        # Someone copies the new list into the robot code.
        robot.kill()
        leds.wait_for_text("The connection to the robot dropped.")
        self.start_robot()
        leds.wait_for_text("The robot has the same mode list.")
        self.assertEqual(leds.count("Warning"), 1)

    def test_a_robot_with_an_old_mode_list_gets_a_warning_each_time_it_connects(self):
        self.write_patterns(READY=GREEN)
        leds = self.start_leds()

        for connections in [1, 2]:
            robot = self.start_plain_robot()
            robot.type("version 0123abcd")
            robot.type("mode READY")
            leds.wait_for(
                f"warning {connections}",
                lambda lines: leds.count("Warning: the robot has another mode list.") == connections,
            )
            leds.wait_for_color(0, 127, 0)
            robot.kill()
            leds.wait_for_no_connection()

    def test_a_robot_that_sends_no_version_gets_a_warning_and_the_mode_still_shows(self):
        self.write_patterns(READY=GREEN)
        leds, robot = self.start_leds(), self.start_plain_robot()

        robot.type("mode READY")

        leds.wait_for_text("Warning: the robot sends a mode, but not the version of its mode list.")
        leds.wait_for_text("/LEDs/modeListVersion")
        leds.wait_for_color(0, 127, 0)

    def start_plain_robot(self):
        return Command(self, REPO / "tests" / "plain_robot.py", self.port)


class MissingVersionTest(unittest.TestCase):
    """What the log says about each moment. Here a test sets the time, so it never has to wait."""

    OURS = "0123abcd"
    GONE = Message(connected=False)
    NOTHING = Message(connected=True)
    MODE = Message(connected=True, mode="READY")
    BOTH = Message(connected=True, mode="READY", mode_list_version=OURS)

    def setUp(self):
        self.said = []
        self.connection = Connection(mock.Mock(say=self.said.append), self.OURS)

    def warnings_after(self, *moments):
        """Go through these moments, each one a time in seconds and a message."""
        for time, message in moments:
            self.connection.update(message, time)
        return sum("not the version" in text for text in self.said)

    def test_it_warns_once_after_a_few_seconds(self):
        self.assertEqual(self.warnings_after((100, self.NOTHING), (200, self.MODE), (202, self.MODE)), 0)
        self.assertEqual(self.warnings_after((210, self.MODE)), 1)
        self.assertEqual(self.warnings_after((211, self.MODE), (9999, self.MODE)), 1)

    def test_it_warns_again_after_a_new_connection(self):
        self.warnings_after((0, self.MODE), (10, self.MODE), (11, self.GONE))

        self.assertEqual(self.warnings_after((12, self.MODE), (14, self.MODE)), 1)
        self.assertEqual(self.warnings_after((22, self.MODE)), 2)

    def test_the_time_without_a_connection_does_not_count(self):
        self.warnings_after((0, self.MODE), (1, self.GONE), (100, self.MODE))

        self.assertEqual(self.warnings_after((101, self.MODE)), 0)

    def test_a_version_that_comes_a_moment_after_the_mode_is_fine(self):
        self.assertEqual(self.warnings_after((0, self.MODE), (2, self.BOTH), (99, self.BOTH)), 0)
        self.assertIn("The robot has the same mode list.", self.said)

    def test_a_robot_that_sends_no_mode_gets_no_warning(self):
        self.assertEqual(self.warnings_after((0, self.NOTHING), (9999, self.NOTHING)), 0)

    def test_a_version_that_comes_after_the_warning_is_still_compared(self):
        self.warnings_after((0, self.MODE), (10, self.MODE), (11, self.BOTH))

        self.assertIn("The robot has the same mode list.", self.said)


class Robot2027Test(LedPiTest):
    def test_it_works_with_a_robot_that_uses_the_2027_networktables(self):
        folder = "Scripts/python.exe" if os.name == "nt" else "bin/python"
        python = REPO / ".venv-2027" / folder
        if not python.exists():
            message = "The 2027 NetworkTables isn't set up. README.md says how, under 'Run the tests'."
            if os.environ.get("CI"):  # GitHub sets this. A pull request must run this test.
                self.fail(message)
            self.skipTest(message)
        self.write_patterns(TELEOP=ALLIANCE, AUTO=ALLIANCE)
        leds = self.start_leds()

        for mode, alliance, color in [("TELEOP", "blue", BLUE), ("AUTO", "red", RED)]:
            robot = Command(
                self, REPO / "tests" / "robot_2027.py", self.port, mode, alliance,
                python=python,
            )
            robot.wait_for_text("NetworkTables 2027.")
            leds.wait_for_color(*color)
            robot.kill()
            leds.wait_for_no_connection()


class BrokenPatternBase(LedPiTest):
    """The strip shows the fallback, which is the alliance color, and the rest still works."""

    def start(self, **patterns):
        self.write_patterns(READY=GREEN, **patterns)
        self.leds, self.robot = self.start_leds(), self.start_robot()
        self.robot.type("red")

    def switch_to(self, mode, *color):
        self.robot.type(mode)
        self.leds.wait_for_color(*color)


class BrokenPatternTest(BrokenPatternBase):
    def test_a_crash_is_recorded_and_the_other_modes_still_work(self):
        self.start(AIMING=f"{DRAW}    oops\n")

        self.switch_to("AIMING", *RED)
        self.leds.wait_for_text("The AIMING pattern has a mistake on line 2 of aiming.py.")
        self.leds.wait_for_text("Python doesn't know the name 'oops'.")
        self.switch_to("READY", 0, 127, 0)

    def test_the_same_crash_is_recorded_less_and_less_often(self):
        self.start(AIMING=f"{DRAW}    oops\n")

        for _ in range(12):
            self.switch_to("AIMING", *RED)
            self.switch_to("READY", 0, 127, 0)

        self.assertEqual(self.leds.count("on line 2 of aiming.py"), 2)
        self.assertEqual(self.leds.count("This has now happened 10 times."), 1)

    def test_a_pattern_that_never_ends_does_not_stop_the_leds(self):
        self.start(AIMING=f"{DRAW}    while True:\n        pass\n", AUTO=ALLIANCE)

        self.switch_to("AIMING", *RED)
        self.robot.type("blue")
        self.leds.wait_for_color(*BLUE)
        self.leds.wait_for_text("The AIMING pattern took too long.")
        self.robot.kill()
        self.leds.wait_for_no_connection()

        self.robot = self.start_robot()
        self.robot.type("red")
        self.switch_to("AIMING", *RED)
        self.switch_to("READY", 0, 127, 0)

    def test_the_last_mode_comes_back_after_a_pattern_that_never_ends(self):
        self.start(
            MOVING=f"{DRAW}    strip.fill((0, 100 + time * 10 % 100, 0))\n",
            LOADING="while True:\n    pass\n",
            C_CODE=f"{DRAW}    sum(range(10**13))\n",
        )

        def wait_until_it_moves(start):
            """Wait for two shades of green. Return where the first one is."""

            def greens(lines):
                frames = self.leds.frames()[start:]
                places = [n for n, frame in enumerate(frames) if len(frame) == 1 and is_green(*frame)]
                return len(places) > 1 and [start + places[0]]

            return self.leds.wait_for("a moving green", greens)[0]

        def is_green(color):
            red, green, blue = color
            return green and not red and not blue

        self.robot.type("MOVING")
        wait_until_it_moves(0)
        for mode in ["LOADING", "C_CODE"]:
            with self.subTest(mode=mode):
                self.switch_to(mode, *RED)
                start = len(self.leds.frames())
                self.robot.type("MOVING")
                # The last green comes back first. It moves again when the patterns do.
                green = wait_until_it_moves(start)
                self.leds.wait_for_text(f"The {mode} pattern took too long.")
                self.assertNotIn({RED}, self.leds.frames()[green:])

    def test_a_pattern_that_stops_python_does_not_stop_the_leds(self):
        for code in [0, 1, 2, 3]:
            with self.subTest(code=code):
                self.start(AIMING=f"{DRAW}    import os\n    os._exit({code})\n")

                self.switch_to("AIMING", *RED)
                self.leds.wait_for_text("The AIMING pattern made Python stop.")
                self.switch_to("READY", 0, 127, 0)
                self.leds.stop()
                self.robot.kill()

    def test_a_pattern_that_gets_stuck_later_shows_the_fallback_until_the_mode_changes(self):
        self.start(
            AIMING="frames = []\n"
            f"{DRAW}    frames.append(time)\n    strip.fill((0, 0, 100))\n"
            "    while len(frames) > 25:\n        pass\n"
        )

        self.switch_to("AIMING", 0, 0, 50)
        self.leds.wait_for_color(*RED)
        self.leds.wait_for_text("The AIMING pattern took too long.")
        self.assertEqual(self.leds.frames()[-1], {RED})
        self.switch_to("READY", 0, 127, 0)
        self.switch_to("AIMING", 0, 0, 50)

    def test_a_slow_pattern_still_shows(self):
        slow = f"from time import sleep\n{DRAW}    sleep(0.3)\n    strip.fill((0, 0, 100))\n"
        self.start(AIMING=slow)

        self.switch_to("AIMING", 0, 0, 50)
        self.leds.wait_for_text("The AIMING pattern is slow.")
        self.assertEqual(self.leds.frames()[-1], {(0, 0, 50)})
        self.switch_to("READY", 0, 127, 0)
        self.assertEqual(self.leds.count("took too long"), 0)

    def test_what_a_pattern_prints_or_reads_changes_nothing(self):
        self.start(AIMING=f"{DRAW}    print('Hello')\n    strip.fill((0, 0, 100))\n    input()\n")

        self.switch_to("AIMING", *RED)  # There is nothing to read, so it crashes.
        self.switch_to("READY", 0, 127, 0)
        self.assertEqual(self.leds.count("Hello"), 0)


@unittest.skipIf(os.name == "nt", "This needs programs that only Mac and Linux have.")
class PatternProcessTest(BrokenPatternBase):
    """A pattern can start programs, and the Python that draws the patterns can fail."""

    def start_with_a_child(self, code):
        """Start with a pattern that starts a child, writes down its number and never ends."""
        number = self.repo / "child.txt"
        self.start(
            AIMING="import os, subprocess, time as clock\n"
            f"{DRAW}"
            f"{code}"
            f"    with open({str(number)!r} + '.new', 'w') as file:\n"
            "        file.write(str(child))\n"
            f"    os.replace({str(number)!r} + '.new', {str(number)!r})\n"
            "    while True:\n"
            "        clock.sleep(0.01)\n"
        )
        self.switch_to("AIMING", *RED)
        self.wait_until("the child", number.exists)
        child = int(number.read_text())
        self.addCleanup(self.end, child)
        return child

    def wait_until(self, what, is_true):
        end = monotonic() + SECONDS
        while not is_true():
            if monotonic() > end:
                self.fail(f"Never saw {what}.")
            sleep(0.05)

    def is_running(self, process):
        try:
            os.kill(process, 0)
        except ProcessLookupError:
            return False
        return True

    def end(self, process):
        if self.is_running(process):
            os.kill(process, signal.SIGKILL)

    FORK = "    child = os.fork()\n    if not child:\n        clock.sleep(600)\n"
    SLEEP = "    child = subprocess.Popen(['sleep', '600']).pid\n"
    # This one leaves our group, and also keeps every file that the worker has open.
    ESCAPE = (
        "    for file in range(3, 30):\n"
        "        try:\n"
        "            os.set_inheritable(file, True)\n"
        "        except OSError:\n"
        "            pass\n"
        "    child = subprocess.Popen(\n"
        "        ['sleep', '600'], close_fds=False, start_new_session=True\n"
        "    ).pid\n"
    )

    def test_what_a_pattern_started_ends_with_it(self):
        for name, code in [("fork", self.FORK), ("sleep", self.SLEEP)]:
            with self.subTest(child=name):
                child = self.start_with_a_child(code)

                self.switch_to("READY", 0, 127, 0)
                self.leds.wait_for_text("The AIMING pattern took too long.")
                self.wait_until("the end of the child", lambda: not self.is_running(child))
                self.robot.kill()
                self.leds.wait_for_no_connection()
                self.leds.stop()

    def test_what_a_pattern_started_ends_when_the_program_stops(self):
        for name, end in [("stops", signal.SIGTERM), ("is killed", signal.SIGKILL)]:
            with self.subTest(program=name):
                child = self.start_with_a_child(self.SLEEP)

                self.leds.signal(end)
                self.leds.wait_until_stopped()

                self.wait_until("the end of the child", lambda: not self.is_running(child))
                self.robot.kill()

    def test_a_program_that_gets_away_does_not_stop_the_leds(self):
        child = self.start_with_a_child(self.ESCAPE)

        self.switch_to("READY", 0, 127, 0)
        self.leds.wait_for_text("The AIMING pattern took too long.")
        self.robot.kill()
        self.leds.wait_for_no_connection()
        self.assertTrue(self.is_running(child))  # Only the program's own group is ended.
        self.assertEqual(self.leds.stop(), 0)
        self.assertEqual(self.leds.frames()[-1], {(0, 0, 0)})

    def test_a_pattern_that_forks_and_goes_on_still_draws(self):
        self.start(
            AIMING="import os\nforked = []\n"
            f"{DRAW}    if not forked:\n        forked.append(os.fork())\n"
            "    strip.fill((0, 0, 100) if forked[0] else (100, 0, 0))\n"
        )

        self.switch_to("AIMING", 0, 0, 50)
        self.switch_to("READY", 0, 127, 0)
        self.assertNotIn({(50, 0, 0)}, self.leds.frames())

    def make_python(self, text):
        """Put a program in place of the Python that draws the patterns, in one step."""
        python = self.repo / "python"
        new = self.repo / "python.new"
        new.write_text(f"#!/bin/sh\n{text}\n", encoding="utf-8")
        new.chmod(0o755)
        new.replace(python)
        return python

    REAL = f'exec "{sys.executable}" "$@"'

    def test_it_tries_again_when_the_patterns_cannot_start(self):
        self.write_patterns(READY=GREEN)
        self.robot = self.start_robot()
        self.robot.type("READY")
        self.leds = self.start_leds_with(self.repo / "python")  # This file isn't there yet.

        self.leds.wait_for_color(*UNKNOWN_ALLIANCE)
        self.leds.wait_for_text("The Python that draws the patterns didn't start.")
        self.make_python(self.REAL)
        self.leds.wait_for_color(0, 127, 0)

    def test_a_failed_start_blames_no_pattern(self):
        moving = f"{DRAW}    strip.fill((0, 100 + time * 10 % 100, 0))\n"
        self.write_patterns(READY=moving, AIMING=f"import os\n{DRAW}    os._exit(0)\n")
        self.robot = self.start_robot()
        self.robot.type("red")
        self.leds = self.start_leds_with(self.make_python(self.REAL))
        self.robot.type("READY")
        self.wait_for_green(0)

        self.make_python("exit 1")
        self.switch_to("AIMING", *RED)
        self.leds.wait_for_text("The AIMING pattern made Python stop.")
        self.robot.type("READY")
        self.leds.wait_for_text("The Python that draws the patterns didn't start.")
        self.leds.wait_for_color(*RED)  # An old frame of READY would look as if it still moves.
        self.make_python(self.REAL)

        start = len(self.leds.frames())
        self.wait_for_green(start)
        self.assertNotIn({RED}, self.leds.frames()[start:])

    def test_no_connection_still_moves_while_the_patterns_cannot_start(self):
        self.write_patterns(AIMING=f"import os\n{DRAW}    os._exit(0)\n")
        self.leds = self.start_leds_with(self.make_python(self.REAL))
        self.robot = self.start_robot()
        self.leds.wait_for_text("Connected to the robot.")
        self.leds.wait_for_no_connection()  # The robot hasn't sent a mode.

        self.make_python("exit 1")
        self.robot.type("AIMING")
        self.leds.wait_for_text("The Python that draws the patterns didn't start.")
        self.robot.kill()
        self.robot = self.start_robot()
        self.leds.wait_for(
            "the robot again", lambda lines: self.leds.count("Connected to the robot.") == 2
        )

        self.leds.wait_for_no_connection()  # The same as before, and it still moves.

    def wait_for_green(self, start):
        """Wait for two shades of green after this frame, so the pattern is really drawn."""

        def two_greens(lines):
            colors = [color for frame in self.leds.frames()[start:] for color in frame]
            return len({color for color in colors if color[1] and not color[0] + color[2]}) > 1

        self.leds.wait_for("a moving green", two_greens)

    def test_a_pattern_that_gets_past_the_engine_still_cannot_break_the_limits(self):
        for name, colors in [
            ("too bright", "[(255, 255, 255)] * 8"),
            ("one is too bright", "[(0, 0, 0)] * 7 + [(0, 128, 0)]"),
            ("no LEDs", "[]"),
            ("too many LEDs", "[(0, 0, 9)] * 9"),
            ("no colors", "None"),
            ("no numbers", "[('a', 0, 0)] * 8"),
            ("below 0", "[(0, 0, -1)] * 8"),
            ("two numbers", "[(0, 0)] * 8"),
        ]:
            with self.subTest(colors=name):
                pattern = "import engine.engine\n"
                pattern += f"engine.engine.dim = lambda colors: ({colors}, 0)\n"
                pattern += "engine.engine.estimate_amps = lambda colors: 0\n"
                self.start(AIMING=f"{pattern}{DRAW}    pass\n")

                self.robot.type("AIMING")
                self.leds.wait_for_text("The AIMING pattern sent colors that the strip can't show.")
                self.leds.wait_for_color(*RED)
                self.switch_to("READY", 0, 127, 0)
                brightest = max(part for frame in self.leds.frames() for color in frame for part in color)
                self.assertLessEqual(brightest, 127)
                self.leds.stop()
                self.robot.kill()

    def answer_with(self, lines):
        """Return a pattern that writes its own answers. These lines write them to file."""
        return (
            f"import json, sys, time as clock\n{DRAW}    frame = sys._getframe()\n"
            "    while 'answers' not in frame.f_locals:\n        frame = frame.f_back\n"
            "    file = frame.f_locals['answers']\n"
            f"    number = frame.f_locals['number']\n{lines}    file.flush()\n"
        )

    def test_a_pattern_that_answers_too_often_cannot_change_the_next_mode(self):
        extra = (
            "    answer = {'number': number, 'colors': [[0, 0, 99]] * 8, 'error': None}\n"
            "    for more in range(100):\n        file.write(json.dumps(answer) + '\\n')\n"
        )
        # The engine's own answer comes long after the pattern's, when we wait for the next one.
        slow = "    answer = {'number': number, 'colors': [[0, 0, 99]] * 8, 'error': None}\n"
        slow += "    file.write(json.dumps(answer) + '\\n')\n    file.flush()\n    clock.sleep(0.5)\n"
        for name, lines in [("many at once", extra), ("one long before", slow)]:
            with self.subTest(answers=name):
                self.start(AIMING=self.answer_with(lines))

                self.robot.type("AIMING")
                self.leds.wait_for_text("The AIMING pattern sent colors that we didn't ask for.")
                self.switch_to("READY", 0, 127, 0)
                self.assertEqual(self.leds.count("The READY pattern"), 0)
                self.leds.stop()
                self.robot.kill()

    def test_a_pattern_that_sends_a_very_long_line(self):
        self.start(AIMING=self.answer_with("    file.write('9' * 50_000_000)\n"))

        self.robot.type("AIMING")
        self.leds.wait_for_text("The AIMING pattern sent colors that the strip can't show.")
        self.switch_to("READY", 0, 127, 0)

    def test_a_pattern_that_answers_for_the_engine_does_not_stop_the_leds(self):
        fine = b'"number": %d, "colors": [' + b", ".join([b"[0, 0, 0]"] * 8) + b"]"
        for answer in [
            b"5",
            b"{}",
            b"not JSON",
            b"{%s}" % fine,
            b'{%s, "error": 5}' % fine,
            b"\xff",
        ]:
            with self.subTest(answer=answer):
                line = f"    file.buffer.write({answer!r}.replace(b'%d', b'%d' % number) + b'\\n')\n"
                self.start(AIMING=self.answer_with(line))

                self.robot.type("AIMING")
                self.leds.wait_for_text("The AIMING pattern sent colors that the strip can't show.")
                self.switch_to("READY", 0, 127, 0)
                self.assertEqual(self.leds.count("Traceback"), 0)
                self.leds.stop()
                self.robot.kill()

    def test_a_pattern_without_memory_is_recorded_and_the_other_modes_still_work(self):
        full = f"def full(*_):\n    raise MemoryError\n{DRAW}"
        for name, pattern in [
            ("no message", f"{DRAW}    raise MemoryError\n"),
            ("a message", f"{DRAW}    raise MemoryError('No memory left.')\n"),
            # The pattern took nearly everything, and then our own code needs a little more.
            ("after it has drawn", f"import json\n{full}    json.dumps = full\n"),
            ("before the next frame", f"import json\n{full}    json.loads = full\n"),
        ]:
            with self.subTest(memory=name):
                self.start(AIMING=pattern)

                self.switch_to("AIMING", *RED)
                self.leds.wait_for_text("The AIMING pattern used too much memory.")
                self.switch_to("READY", 0, 127, 0)
                self.leds.stop()
                self.robot.kill()

    @unittest.skipUnless(sys.platform == "linux", "Only Linux can limit the memory.")
    def test_a_pattern_that_keeps_taking_memory_is_stopped(self):
        for name, line in [
            ("big parts", "bytearray(3_000_000)"),
            ("small parts", "[[part] for part in range(20_000)]"),
        ]:
            with self.subTest(memory=name):
                self.start(AIMING=f"kept = []\n{DRAW}    kept.append({line})\n    strip.fill((0, 0, 9))\n")

                self.robot.type("AIMING")
                self.leds.wait_for_text("The AIMING pattern used too much memory.")
                self.leds.wait_for_color(*RED)
                self.switch_to("READY", 0, 127, 0)
                self.leds.stop()
                self.robot.kill()


class RootTest(LedPiTest):
    def become(self, user, group, own_user=None):
        """Return what stop_being_root does if this user and group own the folder.

        own_user: the number of the user that set_up_led_pi.sh makes, if there is one.
        """
        users = mock.Mock()
        users.getpwnam.side_effect = KeyError
        if own_user:
            users.getpwnam.side_effect = {
                "ledpi-program": mock.Mock(pw_uid=own_user, pw_gid=own_user)
            }.__getitem__
        with mock.patch("led_pi.root.os") as system, mock.patch.dict(sys.modules, pwd=users):
            system.geteuid.return_value = 0
            system.stat.return_value = mock.Mock(st_uid=user, st_gid=group)
            stop_being_root("a folder")
        return system.mock_calls[-3:]

    def test_it_becomes_the_owner_of_the_folder_or_nobody(self):
        for user, group, calls in [
            (1000, 1001, [mock.call.setgroups([]), mock.call.setgid(1001), mock.call.setuid(1000)]),
            (0, 0, [mock.call.setgroups([]), mock.call.setgid(65534), mock.call.setuid(65534)]),
            (1000, 0, [mock.call.setgroups([]), mock.call.setgid(65534), mock.call.setuid(1000)]),
        ]:
            with self.subTest(user=user, group=group):
                self.assertEqual(self.become(user, group), calls)

    def test_it_becomes_its_own_user_if_root_owns_the_folder(self):
        for owner, becomes in [(0, 990), (1000, 1000)]:
            with self.subTest(owner=owner):
                self.assertEqual(
                    self.become(owner, owner, own_user=990)[1:],
                    [mock.call.setgid(becomes), mock.call.setuid(becomes)],
                )

    def test_an_ordinary_user_stays_the_same(self):
        with mock.patch("led_pi.root.os") as system:
            system.geteuid.return_value = 1000
            stop_being_root("a folder")
        self.assertFalse(system.setuid.called)

    @unittest.skipIf(os.name == "nt", "Windows has no root.")
    def test_it_stops_being_root_after_the_strip_starts_and_before_anything_else(self):
        self.write_patterns(READY=GREEN)
        owner = self.repo.stat()
        user, group = owner.st_uid or 65534, owner.st_gid or 65534

        leds = Command(
            self, REPO / "tests" / "pretend_root.py", self.repo / "run_leds.py",
            PYTHONPATH=str(REPO / "tests" / "pretend_library"),
        )

        leds.wait_for_text("GPIO 18 sent")
        first = [line for line in leds.lines if not line.startswith(("GPIO", "Looking"))][:6]
        self.assertEqual(
            first,
            [
                "The library has started.",
                "setgroups []",
                f"setgid {group}",
                f"setuid {user}",
                f"Used the network as user {user}.",
                f"Started another Python as user {user}.",
            ],
        )


@unittest.skipUnless(hasattr(socket, "AF_UNIX"), "Only the system of the LED Pi listens for this.")
class ReadyTest(LedPiTest):
    """The deploy keeps a new version only if the program says that it has started."""

    def start_leds_with_a_listener(self):
        """Start the program as the system of the LED Pi does, and keep what it says."""
        folder = tempfile.TemporaryDirectory(dir="/tmp")  # A long path doesn't work.
        self.addCleanup(folder.cleanup)
        path = f"{folder.name}/notify"
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.addCleanup(self.listener.close)
        self.listener.bind(path)
        self.write_patterns(READY=GREEN)
        options = ["--pretend-strip", "--robot", self.address]
        return Leds(self, self.repo / "run_leds.py", *options, NOTIFY_SOCKET=path)

    def test_it_says_that_it_has_started_once_the_strip_shows_a_frame(self):
        leds = self.start_leds_with_a_listener()

        self.listener.settimeout(SECONDS)
        self.assertEqual(self.listener.recv(100), b"READY=1")
        leds.signal(signal.SIGSTOP)  # So a frame that comes only after this can't count.

        leds.wait_for("a frame", lambda lines: leds.frames(), seconds=1)
        leds.signal(signal.SIGCONT)
        self.listener.settimeout(0.5)
        with self.assertRaises(TimeoutError):  # It says so only once.
            self.listener.recv(100)

    def test_it_has_not_started_while_the_patterns_cannot_draw(self):
        worker = self.repo / "led_pi" / "worker.py"
        worker.write_text(worker.read_text().replace("    limit_memory()\n    req", "    1 / 0\n    req"))
        leds = self.start_leds_with_a_listener()

        leds.wait_for_text("The Python that draws the patterns didn't start.")

        self.listener.settimeout(0.5)
        with self.assertRaises(TimeoutError):
            self.listener.recv(100)


class VersionTest(LedPiTest):
    def test_the_log_starts_with_the_version(self):
        self.write_patterns(READY=GREEN)
        for text, says in [
            (f"{'0123456789' * 4} 2027-02-03 Make READY green\n", "0123456 (2027-02-03, Make READY green)"),
            ("$Format:%H %cs %s$\n", None),  # As in a copy of the repo on a laptop.
        ]:
            with self.subTest(text):
                (self.repo / "led_pi" / "version.txt").write_text(text)
                leds = self.start_leds()
                leds.wait_for_text("Looking for the robot")
                lines = [line for line in leds.lines if "ersion" in line]
                self.assertEqual(lines, [f"Version: {says}"] if says else [])


class SettingsTest(LedPiTest):
    def test_the_robot_address_comes_from_the_settings(self):
        self.write_patterns(READY=GREEN)
        self.write_settings()
        leds, robot = self.start_leds("--pretend-strip"), self.start_robot()

        robot.type("READY")

        leds.wait_for_color(0, 127, 0)

    def test_a_mistake_in_the_season_is_explained(self):
        for file, source, words in [
            ("settings.py", "ROBOT_ADDRESS = 10.44.5.2", "on line 1 of settings.py"),
            ("settings.py", "ROBOT_ADDRESS = ''", "ROBOT_ADDRESS"),
            ("layout.py", "LAYOUT = []", "The layout is empty."),
        ]:
            with self.subTest(source=source):
                self.write_patterns(READY=GREEN)
                (self.season / file).write_text(source, encoding="utf-8")

                leds = self.start_leds()

                self.assertEqual(leds.wait_until_stopped(), 1)
                self.assertIn(words, "\n".join(leds.lines))
                self.assertEqual(leds.count("Traceback"), 0)

    def test_every_wrong_setting_is_listed(self):
        self.write_patterns(READY=GREEN)
        self.write_settings(ROBOT_ADDRESS="10.44.5.2:robot", DATA_PIN=17, CHIP="WS2813B", COLOR_ORDER="GRR")

        leds = self.start_leds()

        self.assertEqual(leds.wait_until_stopped(), 1)
        for name in ["ROBOT_ADDRESS", "DATA_PIN", "CHIP", "COLOR_ORDER"]:
            self.assertEqual(leds.count(f"{name} must be"), 1, leds.lines)

    def test_it_says_how_to_get_the_package_that_it_needs(self):
        self.write_patterns(READY=GREEN)
        for command in ["run_leds.py", "pretend_robot.py"]:
            with self.subTest(command=command):
                without_packages = Command(self, "-S", self.repo / command)

                self.assertEqual(without_packages.wait_until_stopped(), 1)
                without_packages.wait_for_text("pip install -r requirements.txt")
                self.assertEqual(without_packages.count("Traceback"), 0)

    def test_the_section_test_shows_each_section_in_its_own_color(self):
        self.write_patterns(READY=GREEN)

        leds = self.start_leds("--section-test")

        leds.wait_for("a frame", lambda lines: leds.frames())
        self.assertEqual(len(leds.frames()[-1]), len(LAYOUT))


class RealStripTest(LedPiTest):
    """Uses a pretend library, so these can't show that a real strip works."""

    # On the strip, this is (0, 50, 10) after the brightness limit.
    PATTERN = f"{DRAW}    strip.fill((0, 100, 20))\n"

    @unittest.skipIf(os.name == "nt", "Windows has no signal that stops a program cleanly.")
    def test_the_strip_gets_the_colors_in_its_own_order(self):
        self.write_patterns(READY=self.PATTERN)
        robot = self.start_robot()
        robot.type("READY")
        for pin, chip, order, sent in [
            (18, "WS2812", "GRB", "32000a"),
            (12, "SK6812", "RGB", "00320a"),
            (18, "WS2811", "BRG", "0a0032"),
            (21, "SK6812W", "GRB", "32000a00"),
        ]:
            with self.subTest(chip=chip, order=order):
                self.write_settings(DATA_PIN=pin, CHIP=chip, COLOR_ORDER=order)
                leds = self.start_leds_for_real()

                leds.wait_for_text(f"GPIO {pin} sent {' '.join([sent] * 8)}")

                leds.stop()
                dark = " ".join(["00" * (len(sent) // 2)] * 8)
                self.assertEqual(
                    leds.lines[-3:],
                    [f"GPIO {pin} sent {dark}", "The LEDs have stopped.", "The library has stopped."],
                )

    def test_the_library_gets_only_plain_whole_numbers(self):
        self.write_patterns(READY=GREEN)
        code = (
            "from fractions import Fraction\n"
            "from led_pi.real_strip import RealStrip\n"
            "from led_pi.settings import load_settings\n"
            "strip = RealStrip([{'name': 'ring', 'leds': 2}], load_settings('season'))\n"
            "strip.show([(1.0, Fraction(2), True), [255, 0, 0]])\n"
        )

        leds = Command(
            self, "-c", f"import os, sys\nos.chdir({str(self.repo)!r})\nsys.path.insert(0, '')\n{code}",
            PYTHONPATH=str(REPO / "tests" / "pretend_library"),
        )

        self.assertEqual(leds.wait_until_stopped(), 0, leds.lines)
        self.assertIn("GPIO 18 sent 020101 00ff00", leds.lines)

    def test_it_explains_why_the_strip_did_not_start(self):
        self.write_patterns(READY=GREEN)
        for error, words in [
            ("-3 (Hardware revision is not supported)", "rpi-ws281x 5.0.0 doesn't know this board"),
            ("-10 (DMA error)", "DMA error"),
        ]:
            with self.subTest(error=error):
                leds = self.start_leds_for_real(PRETEND_BEGIN_ERROR=error)

                self.assertEqual(leds.wait_until_stopped(), 1, leds.lines)
                leds.wait_for_text(words)
                self.assertEqual(leds.count("Traceback") + leds.count("Segmentation"), 0)

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "This needs a user who isn't root.")
    def test_it_says_when_it_needs_root(self):
        self.write_patterns(READY=GREEN)

        leds = self.start_leds_for_real(PRETEND_BEGIN_ERROR="-5 (mmap() failed)")

        self.assertEqual(leds.wait_until_stopped(), 1, leds.lines)
        leds.wait_for_text("only root can use the strip")

    def test_a_laptop_without_the_library_is_told_what_to_do(self):
        self.write_patterns(READY=GREEN)

        leds = Command(self, self.repo / "run_leds.py")

        self.assertEqual(leds.wait_until_stopped(), 1, leds.lines)
        leds.wait_for_text("--pretend-strip")
        leds.wait_for_text("set_up_led_pi.sh")
        self.assertEqual(leds.count("Traceback"), 0)

    def test_the_board_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "system").mkdir()
            (Path(folder) / "model").write_bytes(b"Raspberry Pi 4 Model B Rev 1.2\0")
            (Path(folder) / "system" / "linux,revision").write_bytes(bytes.fromhex("00d03112"))

            self.assertIn(
                "Raspberry Pi 4 Model B Rev 1.2, revision 0xd03112", explain_unknown_board(folder)
            )


class StopTest(LedPiTest):
    def setUp(self):
        super().setUp()
        if hasattr(signal, "SIGHUP"):
            # Under nohup, the program would ignore this signal too. With a handler here, it doesn't.
            old = signal.signal(signal.SIGHUP, lambda *_: None)
            self.addCleanup(signal.signal, signal.SIGHUP, old)

    @unittest.skipIf(os.name == "nt", "Windows has no nohup.")
    def test_it_goes_on_without_its_terminal_if_someone_asked_for_that(self):
        self.write_patterns(TELEOP=ALLIANCE)
        # This is what the command nohup does.
        code = (
            "import os, signal, sys\n"
            "signal.signal(signal.SIGHUP, signal.SIG_IGN)\n"
            "os.execv(sys.executable, [sys.executable, *sys.argv[1:]])\n"
        )
        file = self.repo / "run_leds.py"
        leds = Leds(self, "-c", code, file, "--pretend-strip", "--robot", self.address)
        robot = self.start_robot()
        robot.type("TELEOP")
        leds.wait_for_color(*UNKNOWN_ALLIANCE)

        leds.signal(signal.SIGHUP)
        robot.type("red")

        leds.wait_for_color(*RED)
        self.assertEqual(leds.stop(), 0)

    def test_the_strip_is_dark_after_the_program_stops(self):
        self.write_patterns(READY=GREEN, AIMING="while True:\n    pass\n")
        signals = [signal.SIGINT] if os.name == "nt" else [signal.SIGINT, signal.SIGTERM, signal.SIGHUP]
        for mode, color in [("READY", (0, 127, 0)), ("AIMING", UNKNOWN_ALLIANCE)]:
            for number in signals:
                with self.subTest(mode=mode, signal=number.name):
                    leds, robot = self.start_leds(), self.start_robot()
                    robot.type(mode)
                    leds.wait_for_color(*color)

                    leds.signal(number)

                    self.assertEqual(leds.wait_until_stopped(), 0)
                    self.assertEqual(leds.frames()[-1], {(0, 0, 0)})
                    self.assertEqual(leds.count("Traceback"), 0)
                    self.assertEqual(leds.lines[-1], "The LEDs have stopped.")
                    robot.kill()


if __name__ == "__main__":
    unittest.main()
