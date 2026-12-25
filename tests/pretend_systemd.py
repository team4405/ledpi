"""Stands in for the parts of systemd that the LED Pi uses. pretend_commands.py uses it.

It really starts the LED Pi program, with the pretend library for the strip. As systemd
does, it reads a service only when someone runs "systemctl daemon-reload", and it waits
until the program says that it has started. It doesn't start a program again after it stops.
It counts that as a restart, because that is what the scripts look at.
"""

import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(os.environ["LED_PI_ROOT"])
STATE = Path(os.environ["PRETEND_STATE"])

# systemd looks in these folders in this order.
SERVICE_FOLDERS = ["run/systemd/system.control", "etc/systemd/system"]

LOADED = STATE / "loaded.service"  # What systemd knows since the last daemon-reload.
JOURNAL = STATE / "journal"
PROGRAM = STATE / "process-program"  # The process ID, while it should run.
SWITCH = STATE / "process-switch"


def systemctl(options):
    """Return the exit code."""
    names = [option for option in options[1:] if not option.startswith("--")]
    process = SWITCH if "ledpi-switch.service" in names else PROGRAM
    if options[0] == "daemon-reload":
        files = [ROOT / folder / "ledpi.service" for folder in SERVICE_FOLDERS]
        LOADED.write_text(next((file.read_text() for file in files if file.exists()), ""))
    elif options[0] == "restart":
        return start_program()
    elif options[0] == "is-active":
        return 0 if is_running(process) else 3
    elif options[0] == "show":
        failed = process.exists() and process is PROGRAM
        state = "active" if is_running(process) else "activating" if failed else "inactive"
        print(f"ActiveState={state}")
        if "--property=NRestarts" in options:
            print(f"NRestarts={int(state != 'active')}")
    return 0


def start_program():
    end_program()
    service = LOADED.read_text()
    command = re.search(r"^ExecStart=(.*)$", service, re.MULTILINE)[1]
    command = [part.replace("/opt/", f"{ROOT}/opt/", 1) for part in command.split()]
    address = f"{os.environ['PRETEND_SOCKETS']}/{os.getpid()}"
    with (
        socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as listener,
        JOURNAL.open("a") as journal,
    ):
        listener.bind(address)
        listener.settimeout(0.05)
        program = subprocess.Popen(
            command,
            env={**os.environ, "NOTIFY_SOCKET": address},
            cwd="/",
            stdin=subprocess.DEVNULL,
            stdout=journal,
            stderr=journal,
            start_new_session=True,
        )
        PROGRAM.write_text(str(program.pid))
        while "Type=notify" in service:
            try:
                if listener.recv(100) == b"READY=1":
                    break
            except TimeoutError:
                pass
            if program.poll() is not None:
                print("Job for ledpi.service failed.", file=sys.stderr)
                return 1
    return 0


def end_program():
    if is_running(PROGRAM):
        os.kill(int(PROGRAM.read_text()), signal.SIGTERM)
        end = time.monotonic() + 10
        while is_running(PROGRAM) and time.monotonic() < end:
            time.sleep(0.02)
    PROGRAM.unlink(missing_ok=True)


def is_running(process):
    try:
        os.kill(int(process.read_text()), 0)
    except (FileNotFoundError, ProcessLookupError, ValueError):
        return False
    return True


def systemd_run(options):
    """Run a command, and then the one in ExecStopPost. Both go on if this process ends."""
    last = ""
    while options[0].startswith("--"):
        if options[0].startswith("--property=ExecStopPost="):
            last = options[0].split("=", 2)[2]
        options = options[1:]
    code = (
        "import pathlib, subprocess, sys\n"
        "result = subprocess.run(sys.argv[3:]).returncode\n"
        "subprocess.run(sys.argv[2].split())\n"
        "pathlib.Path(sys.argv[1]).unlink()\n"
        "sys.exit(result)"
    )
    with JOURNAL.open("a") as journal:
        unit = subprocess.Popen(
            [sys.executable, "-S", "-c", code, str(SWITCH), last, *options],
            stdin=subprocess.DEVNULL,
            stdout=journal,
            stderr=journal,
            start_new_session=True,
        )
        SWITCH.write_text(str(unit.pid))
    return unit.wait()


def journalctl():
    print("\n".join(JOURNAL.read_text().splitlines()[-20:]))
