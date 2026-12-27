"""A pretend LED Pi: a folder with a new system in it, and stand-ins for the system's commands.

The tests run the real set_up_led_pi.sh with it. The script believes that it is root on a
Raspberry Pi, but it changes only this folder. It needs no internet and no Docker. The
stand-ins are in pretend_commands.py.

It can't show that the real commands do what the stand-ins do, or that the real strip
works. Only a real LED Pi can.
"""

import atexit
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from functools import cache
from hashlib import sha256
from pathlib import Path
from time import monotonic, sleep

from tests.seasons import REPO

# The parts of Raspberry Pi OS Lite's own file that matter here.
CONFIG = """\
# Uncomment some or all of these to enable the optional hardware interfaces
#dtparam=i2c_arm=on

# Enable audio (loads snd_bcm2835)
dtparam=audio=on

# Enable DRM VC4 V3D driver
dtoverlay=vc4-kms-v3d

[cm5]
dtoverlay=dwc2,dr_mode=host

[all]
"""

NAMES = [
    "apt-get", "curl", "dpkg", "dpkg-query", "flock", "id", "journalctl", "python3", "rm",
    "setpriv", "sha256sum", "sleep", "sudo", "sync", "systemctl", "systemd-run", "timeout",
    "uname", "useradd",
]


@cache
def make_commands():
    """Return a folder with the stand-ins. A Mac checks each new program, so make them once."""
    folder = Path(tempfile.mkdtemp())
    atexit.register(shutil.rmtree, folder)
    # The Python in a virtual environment. Its pip installs nothing, because it has all it needs.
    python = folder / "in-an-environment"
    python.write_text(
        "#!/bin/sh\n"
        f'if [ "$1 $2" = "-m pip" ]; then shift 2; exec "{folder}/pip" "$@"; fi\n'
        f'PYTHONPATH="{REPO}/tests/pretend_library" exec "{sys.executable}" "$@"\n'
    )
    command = folder / "command"
    command.write_text(
        "#!/bin/sh\n"
        f'exec "{sys.executable}" -S "{REPO}/tests/pretend_commands.py" "${{0##*/}}" "$@"\n'
    )
    for file in [python, command]:
        file.chmod(0o755)
    for name in [*NAMES, "pip"]:
        (folder / name).symlink_to(command)
    return folder


@cache
def make_socket_folder():
    """Return a folder where the pretend systemd listens. A socket can't have a long path."""
    folder = tempfile.mkdtemp(dir="/tmp")
    atexit.register(shutil.rmtree, folder)
    return folder


def kill_group(file):
    """End a process and all that it started, as when the LED Pi suddenly turns off."""
    try:
        os.killpg(int(file.read_text()), signal.SIGKILL)
    except ProcessLookupError:
        pass
    file.unlink(missing_ok=True)


class PretendLedPi:
    """Each attribute is something that a test can change before it runs the script."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.root = self.folder / "root"
        self.opt = self.root / "opt" / "ledpi"
        self.config = self.root / "boot" / "firmware" / "config.txt"
        self.service = self.root / "etc" / "systemd" / "system" / "ledpi.service"
        self.starts_with_system = self.service.parent / "multi-user.target.wants" / "ledpi.service"
        self.trial = self.root / "run" / "systemd" / "system.control" / "ledpi.service"
        self._calls = self.folder / "calls"
        self._state = self.folder / "state"
        self.temporary = self.folder / "temporary"  # Where mktemp makes folders.
        self.system = "Linux"
        self.architecture = "arm64"
        self.user = "0"
        self.internet = "yes"
        self.fails = ""  # The start of a call that fails, such as "apt-get update".
        self.stops = ""  # The start of a call at which someone presses Ctrl+C.
        self.waits = ""  # The start of a call that waits until the test calls go_on.
        self.cuts = ""  # The start of a call at which the connection of ssh drops.
        self.half_removes = ""  # The ID of a version. Only one file goes when rm removes it.
        self.time_limit = "60"  # The most seconds that the script's own time limits last.
        self.current_folder = self.folder  # Where the person is when they run the script.
        self._make_system()

    def _make_system(self):
        self.write(
            "etc/os-release",
            'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nVERSION_CODENAME=trixie\n',
        )
        self.write("boot/firmware/config.txt", CONFIG)
        for folder in ["etc/systemd/system", "opt", "run"]:
            (self.root / folder).mkdir(parents=True)
        self.set_board("Raspberry Pi 4 Model B Rev 1.5", 0xC03115)
        self._state.mkdir()
        self.temporary.mkdir()
        # Raspberry Pi OS Lite has all of these, but not Python's headers.
        for package in ["gcc", "libc6-dev", "python3-venv", "libatomic1"]:
            (self._state / f"package-{package}").touch()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def set_board(self, model, revision):
        folder = self.root / "proc" / "device-tree"
        (folder / "system").mkdir(parents=True, exist_ok=True)
        (folder / "model").write_bytes(model.encode() + b"\0")
        (folder / "system" / "linux,revision").write_bytes(revision.to_bytes(4, "big"))

    def restart(self):
        """Turn it off suddenly and on again. Everything in /run is gone after that."""
        self.turn_off()
        shutil.rmtree(self.root / "run")
        (self.root / "run").mkdir()
        if self.service.exists() and self.starts_with_system.is_symlink():
            for command in ["daemon-reload", "restart"]:
                subprocess.run(
                    [make_commands() / "systemctl", command, "ledpi.service"],
                    env=self.env, capture_output=True, timeout=30,
                )

    def turn_off(self):
        """Stop everything that still runs on it."""
        for process in self._state.glob("process-*"):
            kill_group(process)

    def set_up(self, repo, *options):
        """Run the script. Return its exit code and what it says."""
        self._calls.write_text("")
        return self.wait_for(self.start(repo, *options))

    def wait_for(self, process):
        """Wait until the script ends. Return its exit code and what it says."""
        try:
            text, _ = process.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)  # The script, and all that it started.
            process.communicate()
            raise
        return process.returncode, text

    def wait_until_it_waits(self):
        """Wait until the script has come to the call that waits."""
        end = monotonic() + 30
        while not (self._state / "waiting").exists():
            if monotonic() > end:
                raise TimeoutError("The script never came to the call that waits.")
            sleep(0.05)

    def go_on(self):
        """Let the call that waits go on. No other call waits after that."""
        (self._state / "waiting").rename(self._state / "waited")

    def start(self, repo, *options, output=subprocess.PIPE):
        """Start the script, and don't wait for it."""
        return subprocess.Popen(
            ["bash", str(Path(repo) / "set_up_led_pi.sh"), *options],
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            cwd=self.current_folder,
            # The shell ignores Ctrl+C for tests that run in the background. The script must not.
            preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),
            start_new_session=True,  # So a pretend Ctrl+C doesn't reach the tests.
            env=self.env,
        )

    @property
    def env(self):
        """What the stand-ins have to know. They get it from the script that starts them."""
        return {
            **os.environ,
            "PATH": f"{make_commands()}{os.pathsep}{os.environ['PATH']}",
            "TMPDIR": str(self.temporary),
            "LED_PI_ROOT": str(self.root),
            "PRETEND_CALLS": str(self._calls),
            "PRETEND_STATE": str(self._state),
            "PRETEND_SOCKETS": make_socket_folder(),
            "PRETEND_SYSTEM": self.system,
            "PRETEND_ARCHITECTURE": self.architecture,
            "PRETEND_USER": self.user,
            "PRETEND_INTERNET": self.internet,
            "PRETEND_FAILS": self.fails,
            "PRETEND_STOPS": self.stops,
            "PRETEND_WAITS": self.waits,
            "PRETEND_CUTS": self.cuts,
            "PRETEND_HALF_REMOVES": self.half_removes,
            "PRETEND_TIME_LIMIT": self.time_limit,
        }

    def drop_connection(self):
        """End the connection of the pretend ssh."""
        (self._state / "cut").touch()

    def press_ctrl_c(self):
        """Press Ctrl+C in the terminal of the pretend ssh, which passes it on."""
        (self._state / "ctrl-c").touch()

    @property
    def current(self):
        """The folder of the version that runs after a restart."""
        return (self.opt / "current").resolve()

    @property
    def process(self):
        """The process ID of the program, or None if it doesn't run."""
        try:
            number = int((self._state / "process-program").read_text())
            os.kill(number, 0)
        except (FileNotFoundError, ProcessLookupError):
            return None
        return number

    @property
    def running(self):
        """The folder of the version that runs now, or None."""
        if not self.process:
            return None
        done = subprocess.run(
            ["ps", "-ww", "-o", "args=", "-p", str(self.process)], capture_output=True, text=True, timeout=30
        )
        found = re.search(r"(\S+)/run_leds\.py", done.stdout)
        return Path(found[1]).resolve() if found else None

    @property
    def is_switching(self):
        """True while the LED Pi changes the version."""
        return (self._state / "process-switch").exists()

    def wait_until_it_has_switched(self):
        """The laptop is gone, so wait until the LED Pi has finished by itself."""
        end = monotonic() + 30
        while self.is_switching:
            if monotonic() > end:
                raise TimeoutError("The LED Pi never finished.")
            sleep(0.05)

    @property
    def calls(self):
        """Every command that the last run used, with its options."""
        return self._calls.read_text().splitlines()

    @property
    def requirements(self):
        """What pip read in every run, as text."""
        return (self._state / "requirements").read_text()

    def list_files(self):
        """Return every file, folder and link of the system, with what is in it."""
        found = {}
        for path in sorted(self.root.rglob("*")):
            name = str(path.relative_to(self.root))
            if path.is_symlink():
                found[name] = f"-> {os.readlink(path)}"
            elif path.is_dir():
                found[name] = "a folder"
            else:
                found[name] = sha256(path.read_bytes()).hexdigest()
        return found

    def read_start_command(self):
        """Return the command in the service, with the paths of this pretend system."""
        line = re.search(r"^ExecStart=(.*)$", self.service.read_text(), re.MULTILINE)[1]
        return [part.replace("/opt/", f"{self.root}/opt/", 1) for part in line.split()]
