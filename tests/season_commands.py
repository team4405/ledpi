"""Runs the commands that read a season, in a copy of the repo with a small season."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).parents[1]
ON_A_LAPTOP = [sys.executable, str(REPO / "tests" / "laptop.py")]


class SeasonCommandTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name) / "ledpi"
        no_cache = shutil.ignore_patterns("__pycache__")
        for name in ["engine", "led_pi", "season_check"]:
            shutil.copytree(REPO / name, self.repo / name, ignore=no_cache)
        for name in ["check.py", "make_java.py"]:
            shutil.copy(REPO / name, self.repo)
        self.season = self.repo / "season"
        self.season.mkdir()
        self.java_file = self.repo / "java" / "leds" / "LedMode.java"

    def run_command(self, file, **env):
        """Run a command as on a laptop. Return its exit code and what it says.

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
        self.assertNotIn("Traceback", done.stdout)
        return done.returncode, done.stdout

    def make_java(self):
        """Make the Java file, as after every change to the mode list."""
        code, text = self.run_command("make_java.py")
        self.assertEqual(code, 0, text)
        return text
