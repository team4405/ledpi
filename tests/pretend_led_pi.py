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
    "apt-get", "curl", "dpkg", "dpkg-query", "flock", "id", "journalctl", "python3", "setpriv",
    "sha256sum", "sleep", "sync", "systemctl", "timeout", "uname", "useradd",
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


class PretendLedPi:
    """Each attribute is something that a test can change before it runs the script."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.root = self.folder / "root"
        self.opt = self.root / "opt" / "ledpi"
        self.config = self.root / "boot" / "firmware" / "config.txt"
        self.service = self.root / "etc" / "systemd" / "system" / "ledpi.service"
        self._calls = self.folder / "calls"
        self._state = self.folder / "state"
        self.system = "Linux"
        self.architecture = "arm64"
        self.user = "0"
        self.internet = "yes"
        self.fails = ""  # The start of a call that fails, such as "apt-get update".
        self.stops = ""  # The start of a call at which someone presses Ctrl+C.
        self.waits = ""  # The start of a call that waits until the test calls go_on.
        self.keeps_running = "yes"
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
        """Everything in /run is gone after a restart."""
        shutil.rmtree(self.root / "run")
        (self.root / "run").mkdir()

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

    def start(self, repo, *options):
        """Start the script, and don't wait for it."""
        return subprocess.Popen(
            ["bash", str(Path(repo) / "set_up_led_pi.sh"), *options],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            cwd=self.current_folder,
            # The shell ignores Ctrl+C for tests that run in the background. The script must not.
            preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),
            start_new_session=True,  # So a pretend Ctrl+C doesn't reach the tests.
            env={
                **os.environ,
                "PATH": f"{make_commands()}{os.pathsep}{os.environ['PATH']}",
                "LED_PI_ROOT": str(self.root),
                "PRETEND_CALLS": str(self._calls),
                "PRETEND_STATE": str(self._state),
                "PRETEND_SYSTEM": self.system,
                "PRETEND_ARCHITECTURE": self.architecture,
                "PRETEND_USER": self.user,
                "PRETEND_INTERNET": self.internet,
                "PRETEND_FAILS": self.fails,
                "PRETEND_STOPS": self.stops,
                "PRETEND_WAITS": self.waits,
                "PRETEND_KEEPS_RUNNING": self.keeps_running,
                "PRETEND_TIME_LIMIT": self.time_limit,
            },
        )

    @property
    def current(self):
        """The folder of the version that runs."""
        return (self.opt / "current").resolve()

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
