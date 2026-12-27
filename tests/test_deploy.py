"""Runs the deploy command, as a person would, with a pretend ssh and a pretend LED Pi.

The LED Pi's own scripts and the LED Pi program are the real ones. See pretend_ssh.py,
pretend_led_pi.py and pretend_systemd.py for what isn't.
"""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from time import monotonic, sleep

from led_pi.drawer import LONGEST_START
from tests.git_tools import git_settings, run_git
from tests.leds import DRAW, LAYOUT
from tests.pretend_led_pi import PretendLedPi
from tests.season_commands import ON_A_LAPTOP
from tests.seasons import REPO, copy_repo, write_season

ADDRESS = "sam@ledpi.local"


class DeployTest(unittest.TestCase):
    def setUp(self):
        if os.name == "nt" or not shutil.which("bash") or not shutil.which("git"):
            message = "This test needs a Mac or Linux computer with bash and git."
            if os.environ.get("CI"):  # GitHub sets this. A pull request must run these tests.
                self.fail(message)
            self.skipTest(message)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()

        self.repo = self.folder / "a copy of ledpi"
        copy_repo(
            self.repo, "engine", "led_pi", "season_check", "deploying", "java", "run_leds.py",
            "requirements-led-pi.txt", "set_up_led_pi.sh", "check.py", "make_java.py", "deploy.py",
            ".gitattributes", ".gitignore",
        )
        self.season = self.repo / "season"
        self.pattern = self.season / "patterns" / "ready.py"
        write_season(self.season, LAYOUT, {"READY": draw((0, 9, 0))})
        subprocess.run([sys.executable, "make_java.py"], cwd=self.repo, check=True, capture_output=True)
        self.git("init", "--quiet", "--initial-branch=main")
        self.commit("Make READY green")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

        self.ssh = "works"
        self.ssh_cut = ""
        self.calls = self.folder / "ssh-calls"
        self.led_pi = PretendLedPi(self.folder / "led-pi")
        self.addCleanup(self.led_pi.turn_off)
        self.ssh_folder = self.folder / "bin"
        self.ssh_folder.mkdir()
        ssh = self.ssh_folder / "ssh"
        ssh.write_text(f'#!/bin/sh\nexec "{sys.executable}" -S "{REPO}/tests/pretend_ssh.py" "$@"\n')
        ssh.chmod(0o755)
        self.laptop_path = f"{self.ssh_folder}{os.pathsep}{os.environ['PATH']}"

    def git(self, *arguments):
        return run_git(self.repo, *arguments)

    def commit(self, title):
        """Commit everything, and return the first 7 characters of the commit."""
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", title)
        return self.git("rev-parse", "HEAD")[:7]

    def set_up_led_pi(self):
        """Set up the LED Pi with the code as it is now, and turn it on."""
        code, text = self.led_pi.set_up(self.repo)
        self.assertEqual(code, 0, text)
        self.led_pi.restart()

    def deploy_first_version(self):
        """Set up an LED Pi with an older version, and put this one on it."""
        now = self.pattern.read_text()
        self.pattern.write_text(draw((0, 0, 9)))
        self.set_up_led_pi()
        self.pattern.write_text(now)
        self.assertIn("The new version runs.", self.deploy())
        self.first_calls = self.ssh_calls()

    def make_the_service_a_file(self):
        """The first version of the setup script did that. Now the service is a link."""
        text = self.led_pi.service.read_text()
        self.led_pi.service.unlink()
        self.led_pi.service.write_text(text)

    def start_deploy(self, *options):
        """Start the command, and don't wait for it."""
        self.calls.write_text("")
        led_pi = self.led_pi.env
        return subprocess.Popen(
            [*ON_A_LAPTOP, str(self.repo / "deploy.py"), ADDRESS, *options],
            cwd=self.folder,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env={
                **git_settings(led_pi),
                "PATH": self.laptop_path,
                "TMPDIR": led_pi["TMPDIR"],
                "PRETEND_LED_PI_PATH": led_pi["PATH"],
                "PRETEND_SSH": self.ssh,
                "PRETEND_SSH_CUT": self.ssh_cut,
                "PRETEND_SSH_CALLS": str(self.calls),
                "GITHUB_ACTIONS": "",
            },
            encoding="utf-8",
            start_new_session=True,
        )

    def deploy(self, *options, code=0):
        """Run the command and return what it says. The test fails if the exit code is another."""
        found, text = self.led_pi.wait_for(self.start_deploy(*options))
        self.assertEqual(found, code, text)
        return text

    def ssh_calls(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def show_version(self):
        return self.deploy("--show-version")

    def assert_runs(self, folder):
        """Check that the program runs from this folder, and that it would after a restart."""
        self.assertEqual(self.led_pi.running, folder)
        self.assertEqual(self.led_pi.current, folder)


def draw(color):
    return f"{DRAW}    strip.fill({color})\n"


class GoodDeployTest(DeployTest):
    def test_the_new_version_runs_and_both_versions_are_shown(self):
        first = self.git("rev-parse", "HEAD")[:7]
        self.deploy_first_version()
        self.pattern.write_text(draw((9, 0, 0)))
        second = self.commit("Make READY red")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

        text = self.deploy()

        self.assertRegex(text, rf"Before: {first}, ID \w{{12}} \(2026-02-03, Make READY green\)\n")
        self.assertRegex(text, rf"New:    {second}, ID \w{{12}} \(2026-02-03, Make READY red\)\n")
        self.assertIn("The new version runs.", text)
        self.assertNotIn("Warning", text)
        self.assertNotIn("uncommitted", text)
        self.assertEqual(len(self.ssh_calls()), 1)  # So ssh asks for a password only once.
        self.assert_runs(self.led_pi.current)
        self.assertEqual((self.led_pi.current / "season/patterns/ready.py").read_text(), draw((9, 0, 0)))
        self.assertRegex(self.show_version(), rf"{second}, ID .*\nThe program is running\.\n")

    def test_code_that_is_not_committed_gets_a_warning_and_a_mark(self):
        commit = self.git("rev-parse", "HEAD")[:7]
        self.set_up_led_pi()
        self.pattern.write_text(draw((9, 0, 0)))
        (self.season / "patterns" / "ready_helper.txt").write_text("")
        (self.repo / "docs.md").write_text("This isn't code, so it doesn't matter.")

        text = self.deploy()

        self.assertIn("Warning: This code has changes that aren't committed:", text)
        self.assertIn("    season/patterns/ready.py\n    season/patterns/ready_helper.txt\n", text)
        self.assertNotIn("docs.md", text)
        self.assertIn(f"New:    {commit} + uncommitted changes, ID ", text)
        self.assertIn("The new version runs.", text)
        self.assertIn(f"{commit} + uncommitted changes, ID ", self.show_version())

    def test_a_commit_that_is_not_merged_gets_a_warning(self):
        self.set_up_led_pi()
        self.pattern.write_text(draw((9, 0, 0)))
        self.commit("Make READY red")

        text = self.deploy()

        self.assertIn("Warning: This commit isn't merged into main, as far as this laptop knows.", text)
        self.assertIn("The new version runs.", text)

    def test_a_pattern_that_crashes_is_not_a_failed_start(self):
        """The fallback shows for that pattern, and the other modes work."""
        self.set_up_led_pi()
        with (self.repo / "check.py").open("w") as check:
            check.write("")  # The real one would find it.
        self.pattern.write_text("1 / 0\n")

        self.assertIn("The new version runs.", self.deploy())

    def test_an_led_pi_without_internet(self):
        self.set_up_led_pi()
        before = self.led_pi.current
        self.pattern.write_text(draw((9, 0, 0)))
        self.led_pi.internet = "no"

        self.assertIn("The new version runs.", self.deploy())

        self.assertNotEqual(self.led_pi.current, before)
        self.assert_runs(self.led_pi.current)

    def test_the_same_version_twice(self):
        self.deploy_first_version()
        running = self.led_pi.process

        text = self.deploy()

        self.assertIn("already runs this version", text)
        self.assertEqual(self.led_pi.process, running, "The program started again.")

    def test_an_led_pi_that_does_not_start_the_program_after_a_restart(self):
        """As after a first setup that was cut off near its end."""
        self.set_up_led_pi()
        self.led_pi.starts_with_system.unlink()
        self.led_pi.restart()
        self.assertIsNone(self.led_pi.process)

        self.assertIn("The new version runs.", self.deploy())
        self.led_pi.restart()

        self.assert_runs(self.led_pi.current)

    def test_an_led_pi_whose_service_was_disabled(self):
        """That removes both links. The program still runs, but only until the next restart."""
        self.deploy_first_version()
        self.led_pi.starts_with_system.unlink()
        self.led_pi.service.unlink()

        self.assertIn("already runs this version", self.deploy())
        self.led_pi.restart()

        self.assert_runs(self.led_pi.current)

    def test_it_leaves_nothing_on_the_laptop_or_in_the_home_of_the_person(self):
        """So no login is stored in the repo."""
        self.deploy_first_version()

        self.assertEqual(self.git("status", "--porcelain"), "")
        for path in self.repo.rglob("*"):
            if path.is_file():
                self.assertNotIn(ADDRESS.encode(), path.read_bytes(), path)
        self.assertEqual(list(self.led_pi.temporary.iterdir()), [])


class SameVersionTest(DeployTest):
    """The same commit is the same version, no matter which laptop it comes from."""

    def make_download(self):
        """Return a folder with what GitHub gives as a download of the newest commit."""
        folder = self.folder / "download"
        folder.mkdir()
        archive = self.folder / "download.tar"
        self.git("archive", "--output", str(archive), "HEAD")
        subprocess.run(["tar", "-xf", str(archive), "-C", str(folder)], check=True)
        return folder

    def test_a_laptop_with_windows_line_endings_and_the_download_that_the_setup_uses(self):
        clone, self.repo = self.repo, self.make_download()
        self.set_up_led_pi()
        self.repo = clone
        for path in [*self.repo.rglob("*.py"), *self.repo.rglob("*.txt"), *self.repo.rglob("*.sh")]:
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
            path.chmod(0o755)
        (self.season / "__pycache__").mkdir()
        (self.season / "__pycache__" / "modes.cpython-313.pyc").write_bytes(b"old")
        (self.season / ".DS_Store").write_bytes(b"\0")

        text = self.deploy()

        self.assertIn("already runs this version", text)
        self.assertNotIn("uncommitted", text)

    def test_a_file_that_was_committed_with_windows_line_endings(self):
        """An upload on GitHub's website can do that. git status calls it clean."""
        text = self.pattern.read_bytes().replace(b"\n", b"\r\n")
        self.pattern.write_bytes(text)
        blob = self.git("hash-object", "-w", "--no-filters", str(self.pattern))
        self.git("update-index", "--cacheinfo", f"100644,{blob},season/patterns/ready.py")
        self.git("commit", "--quiet", "--message", "Upload a file")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertEqual(self.git("status", "--porcelain"), "")
        clone, self.repo = self.repo, self.make_download()
        self.assertEqual((self.repo / "season/patterns/ready.py").read_bytes(), text)
        self.set_up_led_pi()
        self.repo = clone

        text = self.deploy()

        self.assertNotIn("Warning", text)
        self.assertNotIn("uncommitted", text)
        self.assertIn("already runs this version", text)

    def test_a_copy_that_git_does_not_know(self):
        commit = self.git("rev-parse", "HEAD")[:7]
        self.set_up_led_pi()
        self.repo = self.make_download()
        (self.repo / "season" / ".DS_Store").write_bytes(b"\0")

        text = self.deploy()

        self.assertIn("Warning: This copy of the repo is a download", text)
        self.assertIn(f"New:    {commit} + maybe uncommitted changes, ID ", text)
        self.assertEqual(list(self.led_pi.current.rglob(".DS_Store")), [])

    def test_a_laptop_without_git(self):
        self.set_up_led_pi()
        self.pattern.write_text(draw((9, 0, 0)))
        self.laptop_path = str(self.ssh_folder)

        text = self.deploy()

        self.assertIn("Warning: This laptop has no git command.", text)
        self.assertIn("can't tell if the code is committed", text)
        self.assertIn("New:    an unknown commit, ID ", text)
        self.assertIn("The new version runs.", text)

    def test_what_a_windows_laptop_gives_to_ssh(self):
        """Windows changes quotes and line ends in a command, and it allows no long ones."""
        self.deploy_first_version()
        self.show_version()

        for call in [*self.first_calls, *self.ssh_calls()]:
            for word in call:
                self.assertNotRegex(word, r'["\n%^]')
            self.assertLess(len(" ".join(call)), 8000)


class StoppedDeployTest(DeployTest):
    """Nothing on the LED Pi changes."""

    def assert_nothing_changes(self, *words, connects=True):
        before, process = self.list_files(), self.led_pi.process

        text = self.deploy(code=1)

        for word in words:
            self.assertIn(word, text)
        self.assertEqual(set(self.list_files().items()) ^ set(before.items()), set())
        self.assertEqual(self.led_pi.process, process, "The program started again.")
        self.assertEqual(bool(self.ssh_calls()), connects)

    def list_files(self):
        """List what is on the LED Pi, without the empty file that says it is busy."""
        files = self.led_pi.list_files()
        files.pop("run/ledpi-setup.lock", None)
        return files

    def test_a_failed_check(self):
        self.set_up_led_pi()
        self.pattern.write_text(f"{DRAW}    strip.fill(green)\n")

        self.assert_nothing_changes(
            "The season isn't safe to use.", "ready.py, line 2", "Nothing was copied.", connects=False
        )

    def test_a_link_in_the_code(self):
        self.set_up_led_pi()
        (self.season / "notes.txt").symlink_to(self.folder / "secret")
        self.assert_nothing_changes("season/notes.txt is a link", connects=False)

    def test_no_connection(self):
        self.set_up_led_pi()
        self.ssh = "refuses"
        self.assert_nothing_changes("can't connect to the LED Pi", "This deploy changed nothing")

    def test_a_connection_that_drops_during_the_copy(self):
        self.set_up_led_pi()
        self.ssh_cut = "10000"
        self.assert_nothing_changes("The connection ended before the deploy did.", "--show-version")
        self.assertEqual(list(self.led_pi.temporary.iterdir()), [])

    def test_a_version_that_needs_other_packages(self):
        self.set_up_led_pi()
        with (self.repo / "requirements-led-pi.txt").open("a") as requirements:
            requirements.write("another-package==1.0\n")
        self.assert_nothing_changes("needs other Python packages", "internet", "Run the script again")

    def test_a_raspberry_pi_that_is_not_an_led_pi(self):
        self.assert_nothing_changes("isn't set up as an LED Pi yet", "docs/set-up-led-pi.md")

    def test_an_led_pi_that_has_to_restart_first(self):
        self.led_pi.set_up(self.repo)
        self.assert_nothing_changes("has to restart first")

    def test_a_laptop_without_ssh(self):
        self.set_up_led_pi()
        self.laptop_path = str(self.folder / "nothing")
        self.assert_nothing_changes("This laptop has no ssh command", connects=False)


class FailedStartTest(DeployTest):
    def assert_goes_back(self, *words, problem="didn't start"):
        """Deploy this version. Check that it fails, and that the version from before runs."""
        before = self.led_pi.current

        text = self.deploy(code=1)

        self.assertIn(f"The new version {problem}, so the last good version runs again:", text)
        self.assertIn(before.name, text.partition("runs again:")[2])
        self.assertNotIn("goes on by itself", text)
        for word in words:
            self.assertIn(word, text)
        self.assert_runs(before)
        self.assertIn(f"ID {before.name}", self.show_version())

    def break_the_program(self):
        (self.repo / "led_pi" / "log.py").write_text("raise OSError('a pretend problem')\n")

    def test_a_program_that_stops_at_once(self):
        self.set_up_led_pi()
        self.break_the_program()
        self.assert_goes_back("OSError: a pretend problem")

    def test_a_program_that_stops_after_the_first_frame(self):
        self.set_up_led_pi()
        with (self.repo / "led_pi" / "ready.py").open("a") as ready:
            ready.write(
                "\n\nimport threading\nthreading.Timer(0.8, os._exit, [1]).start()\n"
            )
        self.assert_goes_back()

    def test_a_program_that_never_shows_a_frame(self):
        self.set_up_led_pi()
        self.led_pi.time_limit = "2"
        worker = self.repo / "led_pi" / "worker.py"
        worker.write_text(worker.read_text().replace("    answer(ready=True)\n", ""))
        self.assert_goes_back(problem="never showed a frame")

    def test_a_mistake_in_the_new_service(self):
        self.set_up_led_pi()
        service = self.repo / "led_pi" / "ledpi.service"
        service.write_text(service.read_text().replace("run_leds.py", "run_led.py"))
        before = self.led_pi.service.read_text()

        self.assert_goes_back("run_led.py")

        self.assertEqual(self.led_pi.service.read_text(), before)

    def test_an_led_pi_that_was_set_up_before_the_program_said_that_it_has_started(self):
        service = self.repo / "led_pi" / "ledpi.service"
        ready = self.repo / "led_pi" / "ready.py"
        new_service, new_ready = service.read_text(), ready.read_text()
        service.write_text(new_service.replace("Type=notify\n", ""))
        ready.write_text("class Ready:\n    def __init__(self, log): pass\n    def say(self): pass\n")
        self.set_up_led_pi()
        self.make_the_service_a_file()
        service.write_text(new_service)
        ready.write_text(new_ready)

        log = self.repo / "led_pi" / "log.py"
        new_log = log.read_text()
        self.break_the_program()
        self.assert_goes_back()
        log.write_text(new_log)

        self.assertIn("The new version runs.", self.deploy())
        self.assertEqual(self.led_pi.service.read_text(), new_service)
        self.led_pi.restart()
        self.assert_runs(self.led_pi.current)

    def test_a_problem_after_the_new_version_was_kept(self):
        """The command names the version that really runs."""
        self.set_up_led_pi()
        before = self.led_pi.current
        self.pattern.write_text(draw((9, 0, 0)))
        self.led_pi.fails = f"rm -f -- {self.led_pi.trial}"

        text = self.deploy()

        self.assertIn("The new version runs.", text)
        self.assertNotEqual(self.led_pi.current, before)
        self.assert_runs(self.led_pi.current)

    def test_an_led_pi_whose_service_cannot_change(self):
        self.set_up_led_pi()
        before = self.led_pi.current
        self.make_the_service_a_file()
        self.pattern.write_text(draw((9, 0, 0)))
        folder = self.led_pi.service.parent
        folder.chmod(0o555)
        self.addCleanup(folder.chmod, 0o755)

        text = self.deploy(code=1)

        self.assertIn("nothing changed", text)
        self.assert_runs(before)

    def test_the_version_from_before_does_not_run_either(self):
        self.break_the_program()
        self.set_up_led_pi()
        self.pattern.write_text(draw((9, 0, 0)))

        text = self.deploy(code=1)

        self.assertIn("the version from before doesn't run either", text)
        self.assertIn("The program is not running.", self.show_version())


class DroppedConnectionTest(DeployTest):
    """The connection drops, or the LED Pi restarts, while it changes the version."""

    def test_a_good_version_starts_by_itself(self):
        self.set_up_led_pi()
        before = self.led_pi.current
        self.pattern.write_text(draw((9, 0, 0)))
        self.led_pi.cuts = "systemctl restart"

        text = self.deploy(code=1)

        laptop = text.partition("The connection ended before the deploy did.")[2]
        self.assertIn("goes on by itself", laptop)
        self.assertIn("--show-version", laptop)
        self.led_pi.wait_until_it_has_switched()
        self.assertNotEqual(self.led_pi.current, before)
        self.assert_runs(self.led_pi.current)

    def test_a_bad_version_goes_back_by_itself(self):
        self.set_up_led_pi()
        before = self.led_pi.current
        (self.repo / "led_pi" / "log.py").write_text("1 / 0\n")
        self.led_pi.cuts = "systemctl restart"

        self.deploy(code=1)

        self.led_pi.wait_until_it_has_switched()
        self.assert_runs(before)

    def test_the_last_good_version_starts_after_a_sudden_restart_in_the_middle(self):
        self.set_up_led_pi()
        before = self.led_pi.current
        self.pattern.write_text(draw((9, 0, 0)))
        self.led_pi.waits = "sleep 5"  # The new version runs, and the LED Pi doesn't trust it yet.
        deploy = self.start_deploy()
        self.led_pi.wait_until_it_waits()
        self.assertNotEqual(self.led_pi.running, before)

        self.led_pi.drop_connection()
        self.led_pi.wait_for(deploy)
        self.led_pi.restart()

        self.assert_runs(before)

    def test_a_drop_while_the_link_changes(self):
        self.set_up_led_pi()
        before = self.led_pi.current
        self.pattern.write_text(draw((9, 0, 0)))
        self.led_pi.waits = "python3 -I -c import os, sys; os.replace"
        deploy = self.start_deploy()
        self.led_pi.wait_until_it_waits()

        self.led_pi.drop_connection()
        self.led_pi.wait_for(deploy)
        self.led_pi.go_on()

        self.led_pi.wait_until_it_has_switched()
        self.assertNotEqual(self.led_pi.current, before)
        self.assert_runs(self.led_pi.current)

    def test_a_sudden_restart_right_after_the_link_changed(self):
        """The new version can have another service, which starts another file."""
        self.set_up_led_pi()
        self.make_the_service_a_file()
        before = self.led_pi.current
        self.move_the_program()
        self.led_pi.waits = f"rm -f -- {self.led_pi.trial}"
        deploy = self.start_deploy()
        self.led_pi.wait_until_it_waits()
        self.assertNotEqual(self.led_pi.current, before)

        self.led_pi.drop_connection()
        self.led_pi.wait_for(deploy)
        self.led_pi.restart()

        self.assertTrue(self.led_pi.process, "Nothing runs.")
        self.assertEqual(self.led_pi.service.resolve(), self.led_pi.current / "led_pi/ledpi.service")

    def move_the_program(self):
        """Make a version whose service starts another file."""
        program = self.repo / "run_leds.py"
        text = program.read_text().replace("resolve().parent", "resolve().parents[1]")
        text = text.replace("import sys\n", "import sys\nsys.path[0] = os.path.dirname(sys.path[0])\n", 1)
        (self.repo / "led_pi" / "moved.py").write_text(text)
        program.write_text("raise SystemExit('This file has moved.')\n")
        service = self.repo / "led_pi" / "ledpi.service"
        service.write_text(service.read_text().replace("run_leds.py", "led_pi/moved.py"))

    def test_another_deploy_waits_for_the_first_one(self):
        self.set_up_led_pi()
        self.pattern.write_text(draw((9, 0, 0)))
        self.led_pi.waits = "sleep 5"
        first = self.start_deploy()
        self.led_pi.wait_until_it_waits()
        self.led_pi.waits = ""

        self.assertIn("already running", self.deploy(code=1))
        self.led_pi.drop_connection()  # Now nothing holds the lock, but the LED Pi is still busy.
        self.led_pi.wait_for(first)
        self.assertIn("already running", self.deploy(code=1))

        self.led_pi.go_on()
        self.led_pi.wait_until_it_has_switched()
        self.assertIn("already runs this version", self.deploy())


class CtrlCTest(DeployTest):
    """The laptop doesn't know how far the LED Pi got, so it must not say what happened there."""

    # What the LED Pi says, before and after it starts the new version.
    NOTHING_CHANGED = "The deploy stopped, and nothing changed."
    GOES_ON = "The LED Pi goes on by itself."

    def setUp(self):
        super().setUp()
        self.set_up_led_pi()
        self.before = self.led_pi.current
        self.pattern.write_text(draw((9, 0, 0)))

    def assert_leaves_it_open(self, text):
        """Check what the laptop says. It is always the last thing."""
        laptop = text.partition("\nThis laptop doesn't follow the deploy any more.")[2]
        self.assertIn("wait 2 minutes", laptop, text)
        self.assertIn("--show-version", laptop)
        for claim in ["changed", "by itself", "stopped", "can't connect"]:
            self.assertNotIn(claim, laptop)

    def assert_nothing_changed(self):
        self.assertFalse(self.led_pi.is_switching)
        self.assert_runs(self.before)

    def test_before_the_new_version_starts(self):
        # At the first two, the LED Pi's script can't say anything yet.
        for step, says in [("sudo", 0), ("flock", 0), ("setpriv", 1), ("sync", 1)]:
            with self.subTest(step=step):
                self.led_pi.stops = step

                text = self.deploy(code=1)

                self.assertEqual(text.count(self.NOTHING_CHANGED), says, text)
                self.assertNotIn("goes on by itself", text)
                self.assert_leaves_it_open(text)
                self.assert_nothing_changed()

    def test_after_the_new_version_starts(self):
        self.led_pi.waits = "systemctl restart"
        deploy = self.start_deploy()
        self.led_pi.wait_until_it_waits()

        self.led_pi.press_ctrl_c()
        code, text = self.led_pi.wait_for(deploy)
        self.led_pi.go_on()

        self.assertEqual(code, 1, text)
        self.assertIn(self.GOES_ON, text)
        self.assertNotIn("nothing changed", text.lower())
        self.assert_leaves_it_open(text)
        self.led_pi.wait_until_it_has_switched()
        self.assertNotEqual(self.led_pi.current, self.before)
        self.assert_runs(self.led_pi.current)

    def test_after_the_last_good_version_is_back(self):
        """The LED Pi has finished, and only checks that this version still runs."""
        (self.repo / "led_pi" / "log.py").write_text("1 / 0\n")
        self.led_pi.stops = "sleep 5"

        text = self.deploy(code=1)

        self.assertNotIn(self.GOES_ON, text)
        self.assertNotIn(self.NOTHING_CHANGED, text)
        self.assert_leaves_it_open(text)
        self.assert_nothing_changed()

    def press_ctrl_c_on_the_laptop(self, deploy):
        """Only the programs on the laptop notice this one, such as before ssh has connected."""
        os.killpg(deploy.pid, signal.SIGINT)
        deploy.wait(timeout=30)  # The LED Pi may still be busy after that.

    def stop_while_ssh_asks_for_a_password(self, *options):
        """Return what the command says."""
        self.ssh = "asks"
        deploy = self.start_deploy(*options)
        end = monotonic() + 30
        while not self.ssh_calls():
            self.assertLess(monotonic(), end, "It never started ssh.")
            sleep(0.05)
        self.press_ctrl_c_on_the_laptop(deploy)
        code, text = self.led_pi.wait_for(deploy)
        self.assertEqual(code, 1, text)
        return text

    def test_while_ssh_asks_for_a_password(self):
        text = self.stop_while_ssh_asks_for_a_password()

        self.assertIn("This deploy changed nothing on the LED Pi.", text)
        self.assertNotIn("can't connect", text)
        self.assert_nothing_changed()

    def test_while_it_asks_for_the_version(self):
        """An earlier deploy can still be changing the version, and the laptop doesn't know that."""
        text = self.stop_while_ssh_asks_for_a_password("--show-version")

        self.assertIn("This command was stopped.", text)
        self.assertNotIn("changed", text)

    def test_when_the_laptop_ends_ssh_after_the_new_version_starts(self):
        """As without a terminal on the LED Pi, which then never hears of it."""
        self.led_pi.waits = "systemctl restart"
        deploy = self.start_deploy()
        self.led_pi.wait_until_it_waits()

        self.press_ctrl_c_on_the_laptop(deploy)
        self.led_pi.go_on()

        code, text = self.led_pi.wait_for(deploy)
        self.assertEqual(code, 1, text)
        self.assertIn("This laptop doesn't follow the deploy any more.", text)
        self.assertNotIn("nothing changed", text.lower())
        self.assertNotIn("changed nothing", text)
        self.assertNotIn("stopped", text)
        self.led_pi.wait_until_it_has_switched()
        self.assert_runs(self.led_pi.current)
        self.assertNotEqual(self.led_pi.current, self.before)


class SwitchTest(unittest.TestCase):
    def test_an_action_that_does_not_exist(self):
        if os.name == "nt" or not shutil.which("bash"):
            self.skipTest("This test needs a Mac or Linux computer with bash.")
        for options in [[], ["tyr", "0123456789ab"]]:
            done = subprocess.run(
                ["bash", REPO / "led_pi" / "switch.sh", *options], capture_output=True, text=True, timeout=30
            )
            self.assertEqual((done.returncode, done.stdout), (2, ""))
            self.assertIn("switch.sh try ID", done.stderr)

    def test_a_deploy_waits_longer_than_the_program_does_for_its_patterns(self):
        """The system may first take 10 seconds to stop the old version."""
        limit = re.search(r"^frame_limit=(\d+)", (REPO / "led_pi" / "switch.sh").read_text(), re.M)
        self.assertGreater(int(limit[1]), LONGEST_START + 10)


class OldVersionsTest(DeployTest):
    def test_a_version_that_was_only_half_removed_is_not_used_again(self):
        self.deploy_first_version()
        old, text = self.led_pi.current, self.pattern.read_text()
        files = {path.relative_to(old) for path in old.rglob("*")}
        self.pattern.write_text(draw((9, 0, 0)))
        self.deploy()
        os.utime(old, (1, 1))
        for number in range(5):
            (self.led_pi.opt / "releases" / f"00000000000{number}").mkdir()
        self.pattern.write_text(draw((0, 0, 9)))
        self.led_pi.half_removes = old.name
        self.deploy(code=1)
        self.led_pi.half_removes = ""
        self.pattern.write_text(text)

        self.deploy()

        self.assertEqual(self.led_pi.current, old)
        self.assertEqual({path.relative_to(old) for path in old.rglob("*")}, files)
        self.assertEqual(list((self.led_pi.opt / "releases").glob(".new*")), [])

    def test_old_versions_do_not_fill_the_card(self):
        self.set_up_led_pi()
        before = self.led_pi.current
        releases = self.led_pi.opt / "releases"
        for number in range(8):
            (releases / f"00000000000{number}").mkdir()
            os.utime(releases / f"00000000000{number}", (10**9 + number, 10**9 + number))
        os.utime(before, (1, 1))
        self.pattern.write_text(draw((9, 0, 0)))

        self.deploy()

        kept = {path.name for path in releases.iterdir()}
        new = {self.led_pi.current.name, *(f"00000000000{number}" for number in range(4, 8))}
        self.assertEqual(kept, {before.name} | new)


if __name__ == "__main__":
    unittest.main()
