"""Runs the commands that read a season, in a copy of the repo with a small season."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.seasons import REPO, copy_repo

ON_A_LAPTOP = [sys.executable, str(REPO / "tests" / "laptop.py")]


class SeasonCommandTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name) / "ledpi"
        copy_repo(self.repo, "engine", "led_pi", "season_check", "check.py", "make_java.py")
        self.season = self.repo / "season"
        self.java_file = self.repo / "java" / "leds" / "LedMode.java"

    def run_command(self, file, crashes=False, **env):
        """Run a command as on a laptop. Return its exit code and what it says.

        crashes: True if the command itself has a mistake.
        env: environment variables to change.
        """
        done = subprocess.run(
            [*ON_A_LAPTOP, str(self.repo / file)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            # GitHub sets this one when it runs the tests.
            env={**os.environ, "GITHUB_ACTIONS": "", **env},
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual("Traceback" in done.stdout, crashes, done.stdout)
        return done.returncode, done.stdout

    def make_java(self):
        """Make the Java file, as after every change to the mode list."""
        code, text = self.run_command("make_java.py")
        self.assertEqual(code, 0, text)
        return text
