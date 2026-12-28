"""Tests for simulate.py, the command that opens the simulator from a copy of the repo."""

import ast
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

from playwright.sync_api import expect

from tests.seasons import write_season
from tests.simulator_page import (
    BLUE,
    DARK,
    GREEN,
    LAYOUT,
    OTHER_PATTERN,
    PATTERN,
    RED,
    REPO,
    START_TIMEOUT,
    SimulatorPageTest,
)

ON_A_LAPTOP = [sys.executable, str(REPO / "tests" / "laptop.py")]

# Stands in for the browser that the command opens. It writes the address in a file.
PRETEND_BROWSER = "import sys; open(sys.argv[1], 'w').write(sys.argv[2])"


def free_port():
    with socket.create_server(("127.0.0.1", 0)) as server:
        return server.getsockname()[1]


class SimulateTest(SimulatorPageTest):
    # Turn the network off in the browser too. Only this computer's own address works.
    browser_arguments = ["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]

    def setUp(self):
        super().setUp()
        # A copy of the repo, with the small season.
        self.repo = self.new_folder() / "ledpi"
        no_cache = shutil.ignore_patterns("__pycache__")
        for folder in ["engine", "simulator"]:
            shutil.copytree(REPO / folder, self.repo / folder, ignore=no_cache)
        shutil.copy(REPO / "simulate.py", self.repo)
        (self.repo / "season").mkdir()
        write_season(
            self.repo / "season", LAYOUT, {"AIMING": PATTERN, "TELEOP": OTHER_PATTERN}
        )
        self.pattern_file = self.repo / "season" / "patterns" / "aiming.py"

    def start_command(self, *options):
        """Run the command in another folder, and return it with the address it opens."""
        opened = self.new_folder() / "address.txt"
        script = opened.with_name("browser.py")
        script.write_text(PRETEND_BROWSER, encoding="utf-8")
        browser = " ".join(
            f"'{path.as_posix()}'" for path in [Path(sys.executable), script, opened]
        )
        command = subprocess.Popen(
            [*ON_A_LAPTOP, str(self.repo / "simulate.py"), *options],
            cwd=opened.parent,
            env={**os.environ, "BROWSER": f"{browser} %s"},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        self.addCleanup(command.stdout.close)
        self.addCleanup(command.wait, timeout=5)
        self.addCleanup(command.kill)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and command.poll() is None:
            if opened.exists() and opened.read_text():
                return command, opened.read_text()
            time.sleep(0.05)
        command.kill()
        self.fail(f"The command didn't open the simulator:\n{command.stdout.read()}")

    def open_with_command(self):
        """Open the simulator with the command, and wait until it is ready."""
        self.command, address = self.start_command("--port", str(free_port()))
        self.site = address.removesuffix("simulator/")
        self.page.goto(address)
        self.wait_until_ready()

    @unittest.skipIf(os.name == "nt", "Windows can't send Ctrl+C to only one program.")
    def test_ctrl_c_stops_the_command(self):
        command, address = self.start_command("--port", str(free_port()))

        command.send_signal(signal.SIGINT)

        self.assertEqual(command.wait(timeout=5), 0)
        text = command.stdout.read()
        self.assertIn(address, text)
        self.assertIn("The simulator has stopped.", text)
        self.assertNotIn("Traceback", text)

    def test_saving_a_pattern_file_updates_the_strip(self):
        self.open_with_command()
        self.expect_strip([GREEN] * 8)
        self.page.evaluate("window.notReloaded = true")
        first_save = os.stat(self.pattern_file)

        for color, shown in [("(255, 0, 0)", RED), ("(0, 0, 255)", BLUE)]:
            source = PATTERN.replace("(0, 255, 0)", color)
            self.pattern_file.write_text(source, encoding="utf-8", newline="\r\n")
            # As if every save is in the same second, so its time looks the same.
            os.utime(self.pattern_file, ns=(first_save.st_atime_ns, first_save.st_mtime_ns))

            self.expect_strip([shown] * 8)
            expect(self.editor).to_have_value(source)

        self.assertTrue(self.page.evaluate("window.notReloaded"))

    def test_everything_works_with_the_network_off(self):
        self.open_with_command()
        reached = "fetch('https://github.com/').then(() => true, () => false)"
        self.assertFalse(self.page.evaluate(reached), "The network is still on.")

        self.expect_logo()
        self.check_keeping_and_handing_in()

        elsewhere = [url for url in self.requests if not url.startswith((self.site, "data:"))]
        self.assertEqual(set(elsewhere), {"https://github.com/"})  # Only the check above.

    def test_a_saved_file_that_is_broken_shows_a_message_until_it_is_fixed(self):
        self.open_with_command()

        self.pattern_file.write_text("while True: pass", encoding="utf-8")
        expect(self.message).to_contain_text("The AIMING pattern took too long.", timeout=15_000)

        self.pattern_file.write_text(PATTERN, encoding="utf-8")
        self.expect_strip([GREEN] * 8, timeout=START_TIMEOUT / 1000)
        expect(self.message).to_be_empty()

    def test_saving_a_file_never_replaces_a_draft(self):
        self.open_with_command()
        self.edit("(0, 255, 0)", "(255, 0, 0)")
        draft = self.editor.input_value()

        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")

        expect(self.draft_warning).to_contain_text("aiming.py has changed")
        expect(self.editor).to_have_value(draft)

        # Saving the draft's own text in the file ends the draft, so files show again.
        self.pattern_file.write_text(draft, encoding="utf-8")
        expect(self.draft_warning).to_be_empty()
        self.pattern_file.write_text(PATTERN.replace("255", "0"), encoding="utf-8")
        self.expect_strip([DARK] * 8)

    def test_the_page_says_when_it_cannot_show_a_file(self):
        self.open_with_command()
        warning = self.page.get_by_role("status").and_(self.page.locator("#files-warning"))
        expect(warning).to_be_empty()

        moved = self.pattern_file.rename(self.pattern_file.with_name("aim.py"))
        expect(warning).to_have_text(
            "aiming.py is missing from season/patterns. "
            "The simulator still uses the last text it had."
        )
        moved.rename(self.pattern_file)
        expect(warning).to_be_empty()

        self.command.kill()

        expect(warning).to_contain_text("Check that the simulate.py command is still running.")
        self.edit("(0, 255, 0)", "(255, 0, 0)")  # The page itself goes on.
        self.expect_strip([RED] * 8)

    def test_the_page_says_when_it_stops_following_files(self):
        self.open_with_command()
        self.editor.evaluate(
            """editor => Object.defineProperty(editor, "value", {
                set() { throw new Error("Something nobody planned for."); },
            })"""
        )

        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")

        expect(self.page.locator("#files-warning")).to_have_text(
            "The page stopped following the files you save. Reload the page to see them."
        )


class CommandTest(unittest.TestCase):
    """What the command says in the terminal. These tests don't need a browser."""

    def run_command(self, *options, before="pass"):
        """Run the command until it stops by itself. Return its exit code and its text."""
        code = (
            f"import runpy, sys; sys.argv = sys.argv[1:]; {before}; "
            "runpy.run_path(sys.argv[0], run_name='__main__')"
        )
        done = subprocess.run(
            [sys.executable, "-c", code, str(REPO / "simulate.py"), *options],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertNotIn("Traceback", done.stderr)
        return done.returncode, done.stderr

    def test_a_port_in_use_says_what_to_do(self):
        with socket.create_server(("127.0.0.1", 0)) as other_program:
            port = other_program.getsockname()[1]

            code, text = self.run_command("--port", str(port))

        self.assertEqual(code, 1)
        self.assertIn(f"Another program is using port {port}.", text)
        self.assertIn(f"http://127.0.0.1:{port}/simulator/", text)
        self.assertIn(f"simulate.py --port {port + 1}", text)

    def test_a_port_that_does_not_exist_says_what_to_do(self):
        code, text = self.run_command("--port", "70000")

        self.assertEqual(code, 2)
        self.assertIn("Pick a number from 1024 to 65535.", text)

    def test_an_old_python_says_what_to_do(self):
        code, text = self.run_command(before="sys.version_info = (3, 8, 20, 'final', 0)")

        self.assertEqual(code, 1)
        self.assertIn("The simulator needs Python 3.9 or newer. This is Python 3.8.", text)
        self.assertIn("https://www.python.org/downloads/", text)

    def test_the_file_has_no_new_kinds_of_statements(self):
        # An old Python has to read the whole file before it can say that it is old. This
        # finds statements such as match. It doesn't find everything, such as newer
        # f-strings. The workflow starts the command with Python 3.9 to find those.
        source = (REPO / "simulate.py").read_text(encoding="utf-8")

        ast.parse(source, feature_version=(3, 6))


if __name__ == "__main__":
    unittest.main()
