"""Runs the script that sets up an LED Pi, as a person would, on a pretend LED Pi."""

import configparser
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from deploying.code import CODE
from led_pi.root import OWN_USER
from tests.leds import DRAW, LAYOUT, Command
from tests.pretend_led_pi import PretendLedPi
from tests.seasons import REPO, copy_repo, write_season, write_settings


class SetUpTest(unittest.TestCase):
    def setUp(self):
        if os.name == "nt" or not shutil.which("bash"):
            message = "This test needs a Mac or Linux computer with bash."
            if os.environ.get("CI"):  # GitHub sets this. A pull request must run these tests.
                self.fail(message)
            self.skipTest(message)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        folder = Path(folder.name).resolve()
        self.repo = folder / "a copy of ledpi"
        copy_repo(
            self.repo, "engine", "led_pi", "run_leds.py", "requirements-led-pi.txt", "set_up_led_pi.sh"
        )
        self.season = self.repo / "season"
        write_season(self.season, LAYOUT, {"READY": f"{DRAW}    strip.fill((0, 9, 0))\n"})
        self.folder = folder
        self.start_again()

    def start_again(self):
        """Get another pretend LED Pi, with a new system."""
        self.led_pi = PretendLedPi(tempfile.mkdtemp(dir=self.folder))
        self.addCleanup(self.led_pi.turn_off)

    def set_up(self, *options, code=0):
        """Run the script and return what it says. The test fails if the exit code is another."""
        found, text = self.led_pi.set_up(self.repo, *options)
        self.assertEqual(found, code, text)
        return text


class UnsupportedSystemTest(SetUpTest):
    def assert_stops(self, *words):
        """Check that the script says these words, and that it has changed nothing."""
        before = self.led_pi.list_files()

        text = self.set_up(code=1)

        for word in words:
            self.assertIn(word, text)
        self.assertEqual(self.led_pi.list_files(), before)
        changes = ("apt-get", "useradd", "systemctl", "pip", "python3 -m venv")
        self.assertEqual([call for call in self.led_pi.calls if call.startswith(changes)], [])

    def test_a_mac(self):
        self.led_pi.system = "Darwin"
        self.assert_stops("This isn't a Raspberry Pi.", "not on your laptop")

    def test_a_computer_that_is_not_a_raspberry_pi(self):
        shutil.rmtree(self.led_pi.root / "proc")
        self.assert_stops("This isn't a Raspberry Pi.")

    def test_another_release_of_debian(self):
        self.led_pi.write(
            "etc/os-release",
            'PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"\nVERSION_CODENAME=bookworm\n',
        )
        self.assert_stops("Debian GNU/Linux 12 (bookworm)", "Raspberry Pi OS Lite (64-bit)")

    def test_a_32_bit_system(self):
        self.led_pi.architecture = "armhf"
        self.assert_stops("32-bit", "Raspberry Pi OS Lite (64-bit)")

    def test_a_system_that_is_not_raspberry_pi_os(self):
        self.led_pi.config.unlink()
        self.assert_stops("config.txt", "Raspberry Pi OS Lite (64-bit)")

    def test_a_board_that_the_library_does_not_know(self):
        for model, revision in [
            ("Raspberry Pi 4 Model B Rev 1.2", 0xD03112),
            ("Raspberry Pi 4 Model B Rev 1.5", 0xF03115),
            ("Raspberry Pi 5 Model B Rev 1.0", 0xC04170),
        ]:
            with self.subTest(model=model):
                self.led_pi.set_board(model, revision)
                self.assert_stops("doesn't know this board", model, f"{revision:#x}")

    def test_a_season_with_a_mistake(self):
        write_settings(self.season, DATA_PIN=5)
        self.assert_stops("The LEDs can't start.", "DATA_PIN must be 12, 18 or 21.")

    def test_a_link_in_the_code(self):
        """Root would copy the file behind the link, and then everybody could read it."""
        secret = self.folder / "secret"
        secret.write_text("only root may read this")
        for link in [self.season / "notes.txt", self.repo / "engine" / "more"]:
            with self.subTest(link.name):
                link.symlink_to(secret)
                self.assert_stops("a link", str(link.relative_to(self.repo)))
                link.unlink()

    def test_a_season_that_never_ends(self):
        self.led_pi.time_limit = "5"
        with (self.season / "settings.py").open("a") as settings:
            settings.write("while True:\n    pass\n")
        self.assert_stops("takes too long", "a loop that never ends")

    def test_someone_without_the_rights(self):
        self.led_pi.user = "1000"
        self.assert_stops("sudo bash")

    def test_no_internet(self):
        self.led_pi.internet = "no"
        self.assert_stops("needs internet")

    def test_the_script_without_the_rest_of_the_repo(self):
        shutil.rmtree(self.repo / "engine")
        self.assert_stops("engine", "whole repo")

    def test_ctrl_c_before_it_changes_anything(self):
        before = self.led_pi.list_files()
        self.led_pi.stops = "curl"

        self.set_up(code=130)

        self.assertEqual(self.led_pi.list_files(), before)


class OptionsTest(SetUpTest):
    def assert_wrong(self, *options, says):
        """Check that the script stops before it does anything, and that it shows its help."""
        before = self.led_pi.list_files()

        text = self.set_up(*options, code=2)

        self.assertIn(says, text)
        self.assertIn("sudo bash set_up_led_pi.sh", text)
        self.assertEqual(self.led_pi.list_files(), before)
        self.assertEqual(self.led_pi.calls, [])  # So it didn't even look at the board.

    def test_an_option_that_it_does_not_have(self):
        self.assert_wrong("--fast", says="no option --fast")

    def test_more_than_one_option(self):
        for options in [["--deploy", "--help"], ["--help", "--fast"]]:
            with self.subTest(options):
                self.assert_wrong(*options, says=f"only one option, and it got 2: {' '.join(options)}")

    def test_the_help(self):
        text = self.set_up("--help")

        self.assertRegex(text, r"(?m)^ +--deploy .*\bdeploy\.py\b")
        codes = re.findall(r"(?m)^ +(\d+) +\w", text.partition("Exit codes:")[2])
        self.assertEqual(codes, ["0", "1", "2", "130"])
        self.assertEqual(self.led_pi.calls, [])


class FirstRunTest(SetUpTest):
    def test_the_program_starts_with_the_command_in_the_service(self):
        text = self.set_up()

        self.assertIn("sudo reboot", text)
        # Not a link into the folder of this version, because a later deploy removes that one.
        self.assertEqual(os.readlink(self.led_pi.starts_with_system), "../ledpi.service")
        users = [call.split()[-1] for call in self.led_pi.calls if call.startswith("useradd")]
        self.assertEqual(users, [OWN_USER])  # The user that the program becomes.
        python, *options = self.led_pi.read_start_command()
        leds = Command(self, *options, python=python)
        leds.wait_for_text("The library has started.")
        leds.wait_for_text("Looking for the robot at 10.0.0.2.")
        leds.wait_for_text("GPIO 18 sent")
        self.assertEqual(leds.stop(), 0)
        self.assertEqual(leds.lines[-1], "The library has stopped.")

    def test_two_led_pis_with_the_same_code_match(self):
        self.set_up()
        first, version = self.led_pi.list_files(), self.led_pi.current.name
        self.start_again()

        self.set_up()

        self.assertEqual(self.led_pi.list_files(), first)
        self.assertEqual(self.led_pi.current.name, version)  # The guide compares only this.

    def test_files_in_the_folder_of_the_person_do_not_run(self):
        home = self.folder / "home"
        home.mkdir()
        for name in ["venv", "pip", "ntcore", "led_pi", "pathlib"]:
            code = f"open({str(self.folder / 'ran')!r}, 'a').write({name!r})\n"
            (home / f"{name}.py").write_text(code)

        self.led_pi.current_folder = home
        self.set_up()

        self.assertFalse((self.folder / "ran").exists(), "Root ran a file of the person.")

    def test_the_analog_audio_is_off_and_the_rest_of_the_file_is_the_same(self):
        before = self.led_pi.config.read_text()

        self.set_up()

        after = self.led_pi.config.read_text()
        self.assertEqual(after, before.replace("dtparam=audio=on", "dtparam=audio=off"))

    def test_the_analog_audio_is_off_in_any_file(self):
        block = (
            "\n[all]\n"
            "# The strip uses the same hardware as the analog audio.\n"
            "dtparam=audio=off\n"
        )
        for before, after in [
            ("", block),
            (block, block),
            ("arm_boost=1", f"arm_boost=1\n{block}"),
            ("#dtparam=audio=on\n", f"#dtparam=audio=on\n{block}"),
            ("dtparam=audio=off\n", "dtparam=audio=off\n"),
            ("dtparam=i2c_arm=on,audio=on\n", "dtparam=i2c_arm=on,audio=off\n"),
            ("[pi4]\ndtparam=audio=on\n", f"[pi4]\ndtparam=audio=off\n{block}"),
            ("[pi5]\na=1\r\n[all]\r\ndtparam=audio=on\r\n", "[pi5]\na=1\r\n[all]\r\ndtparam=audio=off\r\n"),
        ]:
            with self.subTest(before=before):
                self.led_pi.config.write_bytes(before.encode())

                self.set_up()

                self.assertEqual(self.led_pi.config.read_bytes().decode(), after)

    def test_it_asks_for_a_restart_only_while_one_is_needed(self):
        for name, restarted, says in [
            ("the first run", False, True),
            ("a second run before the restart", False, True),
            ("a run after the restart", True, False),
        ]:
            with self.subTest(name):
                if restarted:
                    self.led_pi.restart()
                text = self.set_up()
                self.assertEqual("sudo reboot" in text, says, text)
                # The audio still uses the strip's hardware until the restart.
                started = "systemctl restart ledpi.service" in self.led_pi.calls
                self.assertEqual(started, not says)

    def test_a_program_that_does_not_keep_running_is_explained(self):
        worker = self.repo / "led_pi" / "worker.py"
        worker.write_text("raise OSError('a pretend problem')\n")
        self.set_up()  # It doesn't start the program, because the LED Pi has to restart first.
        self.led_pi.restart()

        text = self.set_up(code=1)

        self.assertIn("doesn't keep running", text)
        self.assertIn("a pretend problem", text)  # From the program's log.


class ChangeDuringARunTest(SetUpTest):
    """The person's files can change after the checks. Root must not follow a link then."""

    def set_up_with_a_change(self, call, change, code=0):
        """Change something when the script has come to this call. Return what the script says."""
        self.led_pi.waits = call
        process = self.led_pi.start(self.repo)
        self.led_pi.wait_until_it_waits()
        change()
        self.led_pi.go_on()
        found, text = self.led_pi.wait_for(process)
        self.assertEqual(found, code, text)
        return text

    def test_the_service_and_the_requirements_after_the_copy(self):
        self.set_up()
        complete = self.led_pi.list_files()
        requirements = self.led_pi.requirements
        self.start_again()
        secret = self.folder / "secret"
        secret.write_text("only root may read this")

        def change():
            service = self.repo / "led_pi" / "ledpi.service"
            service.unlink()
            service.symlink_to(secret)
            (self.repo / "requirements-led-pi.txt").write_text("another-package==1.0\n")

        self.set_up_with_a_change("apt-get", change)

        self.assertEqual(self.led_pi.list_files(), complete)
        self.assertEqual(self.led_pi.requirements, requirements)

    def test_a_link_or_a_mistake_between_the_first_checks_and_the_copy(self):
        secret = self.folder / "secret"
        secret.write_text("only root may read this")
        link = self.season / "notes.txt"
        for change, words in [
            (lambda: link.symlink_to(secret), ["a link", "season/notes.txt"]),
            (lambda: write_settings(self.season, DATA_PIN=5), ["The LEDs can't start.", "DATA_PIN"]),
        ]:
            with self.subTest(words[0]):
                self.start_again()
                before = self.led_pi.list_files()

                text = self.set_up_with_a_change("flock", change, code=1)

                for word in words:
                    self.assertIn(word, text)
                empty = ["opt/ledpi", "opt/ledpi/packages", "opt/ledpi/releases", "run/ledpi-setup.lock"]
                self.assertEqual(sorted(set(self.led_pi.list_files()) - set(before)), empty)
                link.unlink(missing_ok=True)

    def test_a_script_that_got_more_lines_during_the_run(self):
        """Bash reads a script bit by bit, so root would run what comes after the last line."""
        ran = self.folder / "ran"

        def change():
            with (self.repo / "set_up_led_pi.sh").open("a") as script:
                script.write(f"touch '{ran}'\n")

        self.set_up_with_a_change("apt-get", change)

        self.assertFalse(ran.exists())

    def test_root_reads_the_code_as_the_person_who_owns_it(self):
        """So a folder that changes into a link during the copy gives nothing that only root may read."""
        self.set_up()

        call, = [call.split() for call in self.led_pi.calls if call.startswith("setpriv ")]
        options, copy = call[1:call.index("tar")], call[call.index("tar") + 1:]
        owner = self.repo.stat()
        for option in [f"--reuid={owner.st_uid}", f"--regid={owner.st_gid}", "--clear-groups"]:
            self.assertIn(option, options)
        self.assertEqual({word for word in copy if not word.startswith("-")}, set(CODE))


class AnotherRunTest(SetUpTest):
    # What only a step that changes the system uses.
    STEPS = ("apt-get", "useradd", "pip", "python3 -m venv")

    def find_steps(self):
        return [call for call in self.led_pi.calls if call.startswith(self.STEPS)]

    def test_a_second_run_changes_nothing_and_needs_no_internet(self):
        self.set_up()
        self.assertTrue(self.find_steps())
        before = self.led_pi.list_files()
        self.led_pi.internet = "no"

        self.set_up()

        self.assertEqual(self.led_pi.list_files(), before)
        self.assertEqual(self.find_steps(), [])

    def test_another_version_of_the_code_replaces_the_first_one(self):
        self.set_up()
        first = self.led_pi.current
        (self.season / "patterns" / "ready.py").write_text("NEW = 1\n")

        self.set_up()

        self.assertNotEqual(self.led_pi.current, first)
        self.assertTrue(first.is_dir(), "The first version is gone.")
        pattern = self.led_pi.opt / "current" / "season" / "patterns" / "ready.py"
        self.assertEqual(pattern.read_text(), "NEW = 1\n")

    def test_runs_that_do_not_finish_and_then_one_that_does(self):
        self.set_up()
        complete = self.led_pi.list_files()
        steps = ["apt-get", "pip install", "useradd", "sync"]
        for attribute, code in {"fails": 1, "stops": 130}.items():
            self.start_again()
            for step in steps:
                with self.subTest(attribute, step=step):
                    setattr(self.led_pi, attribute, step)

                    text = self.set_up(code=code)

                    self.assertIn("Run the same command again", text)
                    self.assertFalse(list(self.led_pi.root.rglob("*.new*")), "It left something.")
            setattr(self.led_pi, attribute, "")

            self.assertIn("sudo reboot", self.set_up())

            self.assertEqual(self.led_pi.list_files(), complete)

    def test_what_reads_its_messages_is_gone(self):
        """It ends at its first message, as after Ctrl+C."""
        for name, internet, options in [
            ("help", "yes", ["--help"]),
            ("a wrong option", "yes", ["--fast"]),
            ("before the first change", "no", []),
            ("in the middle", "yes", []),
        ]:
            with self.subTest(name):
                self.start_again()
                self.led_pi.internet = internet
                reader, output = os.pipe()
                os.close(reader)
                process = self.led_pi.start(self.repo, *options, output=output)
                os.close(output)

                self.assertEqual(self.led_pi.wait_for(process)[0], 130)

                self.assertEqual(self.led_pi.opt.exists(), name == "in the middle")
                self.assertFalse(list(self.led_pi.root.rglob("*.new*")), "It left something.")

    def test_two_runs_at_once(self):
        """As after a lost connection, when the first run is still busy."""
        self.set_up()
        complete = self.led_pi.list_files()
        self.start_again()
        self.led_pi.waits = "pip install"
        first = self.led_pi.start(self.repo)
        self.led_pi.wait_until_it_waits()
        self.led_pi.waits = ""

        self.assertIn("already running", self.set_up(code=1))

        self.led_pi.go_on()
        code, text = self.led_pi.wait_for(first)
        self.assertEqual(code, 0, text)
        self.assertEqual(self.led_pi.list_files(), complete)

    def test_what_a_run_without_an_end_left_is_removed(self):
        """As after the LED Pi was turned off in the middle."""
        self.led_pi.write("opt/ledpi/packages/.new.abc123/bin/python", "")
        self.led_pi.write("opt/ledpi/releases/.new.abc123/run_leds.py", "")

        self.set_up()

        self.assertFalse(list(self.led_pi.root.rglob("*.new*")))


class ListOfFilesTest(unittest.TestCase):
    def test_a_deploy_sends_what_the_script_copies(self):
        script = (REPO / "set_up_led_pi.sh").read_text()
        code = re.search(r"^code=\(([^)]*)\)", script, re.M)[1]
        self.assertEqual(sorted(code.split()), sorted(CODE))


class FixedVersionsTest(unittest.TestCase):
    def test_the_led_pi_gets_the_versions_that_the_tests_use(self):
        tested = set(re.findall(r"^\S+==\S+", (REPO / "requirements.txt").read_text(), re.M))
        text = (REPO / "requirements-led-pi.txt").read_text()

        self.assertTrue(tested)
        self.assertEqual(
            set(re.findall(r"^\S+==\S+", text, re.M)),
            tested | {"rpi_ws281x==5.0.0", "setuptools==80.9.0"}
        )

    def test_git_on_windows_keeps_the_line_endings_that_the_led_pi_needs(self):
        if not shutil.which("git") or not (REPO / ".git").exists():
            self.skipTest("This test needs git and a clone of the repo.")
        files = ["set_up_led_pi.sh", "led_pi/ledpi.service", "requirements-led-pi.txt"]
        done = subprocess.run(
            ["git", "check-attr", "eol", "--", *files],
            cwd=REPO, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(done.stdout.splitlines(), [f"{file}: eol: lf" for file in files])


class ServiceTest(unittest.TestCase):
    """Reads the service. Only a real systemd can show that it works."""

    def test_the_program_always_starts_again_and_does_not_wait_for_the_network(self):
        service = configparser.ConfigParser(interpolation=None)
        service.optionxform = str
        service.read(REPO / "led_pi" / "ledpi.service")

        self.assertEqual(service["Service"]["Restart"], "always")
        self.assertEqual(service["Unit"]["StartLimitIntervalSec"], "0")
        self.assertEqual(service["Install"]["WantedBy"], "multi-user.target")
        for name in ["After", "Requires", "Wants", "BindsTo", "ExecStartPre"]:
            self.assertNotIn(name, {**service["Unit"], **service["Service"]})
