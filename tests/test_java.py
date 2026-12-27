"""Tests for make_java.py, the command that makes the robot code's copy of the mode list."""

import os
import re
import subprocess
import tempfile
import unittest
from itertools import product

from led_pi import topics
from led_pi.mode_list import find_version
from tests.java_tools import compile_java, find_java, find_wpilib
from tests.season_commands import REPO, SeasonCommandTest
from tests.seasons import write_season

# The modes in the starter's season/modes.py. If the starter gets another mode there, change
# this list too. Otherwise, ExampleTest skips its tests as soon as Leds.java uses that mode.
STARTER_MODES = ["DISABLED", "AUTO", "TELEOP", "AIMING", "READY", "LOW_BATTERY"]
PATTERN = "def draw(strip, alliance, time):\n    strip.fill(alliance.color)\n"


class MakeJavaTest(SeasonCommandTest):
    def write_modes(self, source, newline="\n"):
        (self.season / "modes.py").write_text(source, encoding="utf-8", newline=newline)

    def make_version(self, source, newline="\n"):
        """Make the Java file from this mode list, and return the version in it."""
        self.write_modes(source, newline)
        self.make_java()
        return re.search(r'return "(.*)";', self.java_file.read_text(encoding="utf-8"))[1]

    def test_the_java_file_has_every_mode_and_the_version(self):
        self.write_modes('MODES = ["READY", "AUTO", "LOW_BATTERY"]\n')

        text = self.make_java()

        self.assertIn("java/leds/LedMode.java", text)
        java = self.java_file.read_text(encoding="utf-8")
        modes = re.search(r"public enum LedMode \{\n(.*?);", java, re.DOTALL)[1]
        self.assertEqual(modes.split(",\n"), ["  AUTO", "  LOW_BATTERY", "  READY"])
        # From another program: printf '["AUTO", "LOW_BATTERY", "READY"]' | shasum -a 256
        self.assertIn('return "7aff4973";', java)

    def test_the_version_stays_the_same_when_the_modes_do(self):
        version = self.make_version('MODES = ["AUTO", "READY"]\n')
        java = self.java_file.read_bytes()

        for change, source, newline in [
            ("comments and spacing", "# New.\nMODES = [\n    'AUTO',  # First.\n\n    'READY',\n]\n", "\n"),
            ("Windows line endings", 'MODES = [\n    "AUTO",\n    "READY",\n]\n', "\r\n"),
            ("another order", 'MODES = ["READY", "AUTO"]\n', "\n"),
        ]:
            with self.subTest(change=change):
                self.assertEqual(self.make_version(source, newline), version)
                self.assertEqual(self.java_file.read_bytes(), java)

    def test_every_other_mode_list_has_another_version(self):
        versions = {
            self.make_version(f"MODES = {modes!r}\n")
            for modes in [
                ["AUTO", "READY"],
                ["AUTO", "READY", "AIMING"],
                ["AUTO"],
                ["AUTO", "REDY"],
                ["AUTO", "Ready"],
                ["AUTOREADY"],
            ]
        }

        self.assertEqual(len(versions), 6, versions)

    def test_a_mode_list_with_a_problem_does_not_change_the_java_file(self):
        self.write_modes('MODES = ["AUTO"]\n')
        self.make_java()
        java = self.java_file.read_bytes()

        for source, words in [
            ('MODES = [\n    "AUTO",\n    "new",\n]\n', "modes.py, line 3\n    'new' can't be"),
            ('MODES = ["AUTO", "READY", "AUTO"]\n', "'AUTO' is in the list more than once."),
            ("MODES = []\n", "The mode list is empty."),
            ("MODES = [\n", "A bracket on this line is never closed."),
            ("MODES = ['AUTO', 5]\n", "This one is 5."),
            ('MODES = ["AUTO"]\nimport os\n', "This file can have only the list MODES."),
        ]:
            with self.subTest(source=source):
                self.write_modes(source)

                code, text = self.run_command("make_java.py")

                self.assertEqual(code, 1, text)
                self.assertIn(words, text)
                self.assertIn("The Java file wasn't changed.", text)
                self.assertEqual(self.java_file.read_bytes(), java)


class CheckJavaTest(SeasonCommandTest):
    """check.py fails if the Java file in the repo doesn't match the mode list."""

    def setUp(self):
        super().setUp()
        self.write_modes("AUTO", "READY")
        self.make_java()

    def write_modes(self, *modes):
        write_season(self.season, [{"name": "ring", "leds": 3, "center": (0, 0), "radius": 1}], dict.fromkeys(modes, PATTERN))

    def assert_out_of_date(self):
        code, text = self.run_command("check.py")

        self.assertEqual(code, 1, text)
        self.assertIn(": java/leds/LedMode.java\n", text)
        self.assertIn("doesn't match the mode list in season/modes.py", text)
        self.assertIn("python3 make_java.py", text)
        self.assertIn("It has 1 problem.", text)

        self.make_java()
        self.assert_safe()

    def assert_safe(self):
        code, text = self.run_command("check.py")

        self.assertEqual(code, 0, text)

    def test_the_mode_list_changed(self):
        self.write_modes("AUTO", "READY", "AIMING")

        self.assert_out_of_date()

    def test_someone_changed_the_java_file(self):
        java = self.java_file.read_text(encoding="utf-8")
        for change, source in [
            ("a mode", java.replace("READY", "REDY")),
            ("the version", java.replace('return "', 'return "1')),
        ]:
            with self.subTest(change=change):
                self.java_file.write_text(source, encoding="utf-8")

                self.assert_out_of_date()

    def test_the_java_file_is_missing(self):
        self.java_file.unlink()

        self.assert_out_of_date()

    def test_windows_line_endings_are_fine(self):
        # Git gives a file these on Windows.
        java = self.java_file.read_bytes()
        self.java_file.write_bytes(java.replace(b"\n", b"\r\n"))

        self.assert_safe()

    def test_only_the_mode_list_has_to_be_fixed_first(self):
        self.write_modes("AUTO", "READY", "new")

        code, text = self.run_command("check.py")

        self.assertEqual(code, 1, text)
        self.assertNotIn("LedMode.java", text)


class ExampleTest(SeasonCommandTest):
    """Runs the real Leds.java, with pretend parts of WPILib that say what the robot is doing."""

    def setUp(self):
        super().setUp()
        example = REPO / "java" / "leds" / "Leds.java"
        self.skip_if_a_season_changed(example)
        java = find_java(self, oldest=17)
        (self.season / "modes.py").write_text(f"MODES = {STARTER_MODES!r}\n", encoding="utf-8")
        self.make_java()
        self.classes = self.repo / "classes"
        pretend = (REPO / "tests" / "pretend_wpilib").rglob("*.java")
        files = [self.java_file, example, *pretend]
        compile_java(self, java, files, self.classes)
        self.java = java / "java"

    def skip_if_a_season_changed(self, example):
        """Skip these tests if a season has other modes, and its example uses them.

        With the starter's mode list they always run, so a mistake in the example can't hide.
        """
        mode_file = example.with_name("LedMode.java").read_text(encoding="utf-8")
        used = set(re.findall(r"LedMode\.(\w+)\b(?!\()", example.read_text(encoding="utf-8")))
        if find_version(STARTER_MODES) not in mode_file and used != set(STARTER_MODES):
            self.skipTest("Leds.java has other modes than the starter's example.")

    def send(self, *situations):
        """Return what the robot sends in each situation, as {topic: value}.

        Each situation has only what is different from a good robot that waits for a match.
        """
        usual = {
            "seconds": 0, "disabled": True, "autonomous": False, "volts": 12.8,
            "alliance": "none", "aiming": False, "ready": False,
        }
        lines = [
            " ".join(str(value) for value in {**usual, **situation}.values())
            for situation in situations
        ]
        done = subprocess.run(
            [self.java, "-cp", self.classes, "runner.RunLeds"],
            input="\n".join(lines),
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        answers = []
        for line in done.stdout.splitlines():
            sent = [part.split("=") for part in line.split()]
            topics_sent = [topic for topic, value in sent]
            self.assertEqual(topics_sent.count(topics.MODE), 1, line)
            answers.append(dict(sent))
        self.assertEqual(len(answers), len(situations))
        return answers

    def modes(self, *situations):
        return [sent[topics.MODE] for sent in self.send(*situations)]

    def test_it_sends_one_mode_in_priority_order(self):
        cases = [
            ({}, "DISABLED"),
            ({"autonomous": True, "aiming": True, "ready": True}, "DISABLED"),
            ({"disabled": False, "aiming": True, "ready": True}, "READY"),
            ({"disabled": False, "autonomous": True, "aiming": True, "ready": True}, "READY"),
            ({"disabled": False, "ready": True}, "READY"),
            ({"disabled": False, "aiming": True}, "AIMING"),
            ({"disabled": False, "autonomous": True, "aiming": True}, "AIMING"),
            ({"disabled": False, "autonomous": True}, "AUTO"),
            ({"disabled": False}, "TELEOP"),
        ]

        modes = self.modes(*(situation for situation, _ in cases))

        self.assertEqual(modes, [mode for _, mode in cases])

    def test_it_sends_low_battery_only_while_the_robot_is_disabled(self):
        low = {"volts": 11.0}
        enabled = [
            {"seconds": 10 + number, "disabled": False, "autonomous": a, "aiming": b, "ready": c}
            for number, (a, b, c) in enumerate(product([True, False], repeat=3))
        ]

        modes = self.modes(
            low,
            {**low, "seconds": 5},
            *({**low, **situation} for situation in enabled),
            {**low, "seconds": 21},
            {"seconds": 22},
        )

        self.assertEqual(modes[1], "LOW_BATTERY")
        self.assertNotIn("LOW_BATTERY", modes[2:-2])
        self.assertEqual(modes[-2:], ["LOW_BATTERY", "DISABLED"])

    def test_a_low_voltage_while_driving_does_not_show_when_the_robot_stops(self):
        # Between auto and teleop, the robot is disabled for a moment.
        modes = self.modes(
            {"seconds": 0, "disabled": False, "autonomous": True, "volts": 11.0},
            {"seconds": 15, "disabled": False, "autonomous": True, "volts": 11.0},
            {"seconds": 15.1, "volts": 11.5},
            {"seconds": 16, "volts": 12.4},
            {"seconds": 17, "disabled": False},
        )

        self.assertEqual(modes, ["AUTO", "AUTO", "DISABLED", "DISABLED", "TELEOP"])

    def test_low_battery_shows_after_the_voltage_has_been_low_for_2_seconds(self):
        modes = self.modes(
            {"seconds": 10},
            {"seconds": 11.9, "volts": 11.9},
            {"seconds": 12.1, "volts": 11.9},
        )

        self.assertEqual(modes, ["DISABLED", "DISABLED", "LOW_BATTERY"])

    def test_a_voltage_that_goes_up_and_down_does_not_make_the_leds_flash(self):
        modes = self.modes(
            *({"seconds": n / 50, "volts": 11.9 if n % 5 else 12.1} for n in range(500))
        )

        self.assertEqual(set(modes), {"DISABLED"})

    def test_it_sends_an_unknown_alliance_until_the_real_one_is_known(self):
        sent = self.send({}, {"alliance": "RED"}, {"alliance": "BLUE"}, {"alliance": "none"})

        alliances = [values[topics.ALLIANCE] for values in sent]
        self.assertEqual(alliances, ["unknown", "red", "blue", "unknown"])

    def test_it_sends_the_version_of_its_mode_list(self):
        first, *_ = self.send({})

        self.assertEqual(first[topics.MODE_LIST_VERSION], find_version(STARTER_MODES))


class CompileTest(unittest.TestCase):
    def test_the_java_files_compile_with_wpilib_2027(self):
        java = find_java(self, oldest=25)  # WPILib 2027 needs this one.
        wpilib = os.pathsep.join(map(str, find_wpilib(self)))
        files = sorted((REPO / "java").rglob("*.java"))
        self.assertEqual([file.name for file in files], ["LedMode.java", "Leds.java"])

        # If this can't find a mode, Leds.java uses one that isn't in the mode list.
        with tempfile.TemporaryDirectory() as folder:
            compile_java(self, java, files, folder, "-cp", wpilib)


if __name__ == "__main__":
    unittest.main()
