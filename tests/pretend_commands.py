"""Stand-ins for the commands that the scripts on the LED Pi use. See pretend_led_pi.py.

Each one does what the real command does, as far as the script needs it. They keep what
they "install" as empty files in the folder PRETEND_STATE.
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

NEED_INTERNET = ["apt-get", "curl", "pip"]
FAILURES = {"apt-get": 100, "curl": 6}  # The exit code of a call that fails. The others return 1.


def answer(name, options):
    """Return the exit code."""
    state = Path(os.environ["PRETEND_STATE"])
    call = " ".join([name, *options])
    if starts_with(call, "PRETEND_STOPS"):
        os.killpg(0, signal.SIGINT)  # Ctrl+C reaches every program in the terminal.
    offline = name in NEED_INTERNET and os.environ["PRETEND_INTERNET"] != "yes"
    if offline or starts_with(call, "PRETEND_FAILS"):
        print(f"{name}: this is a pretend problem", file=sys.stderr)
        return FAILURES.get(name, 1)
    if starts_with(call, "PRETEND_WAITS") and not (state / "waited").exists():
        (state / "waiting").touch()
        end = time.monotonic() + 60
        while (state / "waiting").exists() and time.monotonic() < end:
            time.sleep(0.05)
    if starts_with(call, "PRETEND_CUTS"):
        cut = state / "cut"
        cut.touch()  # tests/pretend_ssh.py waits for this.
        end = time.monotonic() + 10
        while cut.exists() and time.monotonic() < end:
            time.sleep(0.02)
    if name == "uname":
        print(os.environ["PRETEND_SYSTEM"])
    elif call == "dpkg --print-architecture":
        print(os.environ["PRETEND_ARCHITECTURE"])
    elif name == "dpkg-query":
        if not (state / f"package-{options[-1]}").exists():
            return 1
        print("ii ", end="")
    elif name == "apt-get" and "install" in options:
        for package in options[options.index("install") + 1 :]:
            (state / f"package-{package}").touch()
    elif name == "id":
        if options == ["-u"]:
            print(os.environ["PRETEND_USER"])
        elif not (state / f"user-{options[-1]}").exists():
            return 1
    elif name == "useradd":
        (state / f"user-{options[-1]}").touch()
    elif name == "sha256sum":
        from hashlib import sha256

        for path in options or ["-"]:
            data = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
            print(f"{sha256(data).hexdigest()}  {path}")
    elif name == "systemctl":
        import pretend_systemd

        return pretend_systemd.systemctl(options)
    elif name == "systemd-run":
        import pretend_systemd

        return pretend_systemd.systemd_run(options)
    elif name == "journalctl":
        import pretend_systemd

        pretend_systemd.journalctl()
    elif name == "sudo":  # It becomes root, and it leaves out most of the environment.
        os.environ["PRETEND_USER"] = "0"
        os.execvp(options[0], options)
    elif name == "rm":
        return remove(options)
    elif name == "sleep":
        time.sleep(min(float(options[0]), 1))  # Enough for a program that stops soon.
    elif name == "flock":
        import fcntl

        try:  # The last option is the number of a file that the script has opened.
            fcntl.flock(int(options[-1]), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 1
    elif name == "setpriv":  # It starts a command as another user. The tests have only one.
        command = [option for option in options if not option.startswith("--")]
        os.execvp(command[0], command)
    elif name == "timeout":
        while options[0].startswith("--"):
            options = options[1:]
        limit = min(float(options[0]), float(os.environ["PRETEND_TIME_LIMIT"]))
        try:
            return subprocess.run(options[1:], timeout=limit).returncode
        except subprocess.TimeoutExpired:
            return 124
    elif name == "pip":
        with open(state / "requirements", "a", encoding="utf-8") as requirements:
            requirements.write(Path(options[-1]).read_text(encoding="utf-8"))
    elif options[-3:-1] == ["-m", "venv"]:
        # The real Python imports a file with this name from the current folder first.
        subprocess.run([sys.executable, *options[:-3], "-c", "import venv"], check=True)
        python = Path(options[-1]) / "bin" / "python"
        python.parent.mkdir()
        commands = Path(os.environ["PATH"].split(os.pathsep)[0])
        python.symlink_to(commands / "in-an-environment")
    elif name == "python3":
        os.execv(sys.executable, [sys.executable, *options])
    return 0


def remove(options):
    """Do what rm does. Or remove one file and fail, as when the LED Pi suddenly restarts."""
    half = os.environ["PRETEND_HALF_REMOVES"]
    for option in options:
        if half and half in option and (files := sorted(Path(option).glob("season/patterns/*"))):
            files[0].unlink()
            return 1
    return subprocess.run(["/bin/rm", *options]).returncode


def starts_with(call, variable):
    return bool(os.environ[variable]) and call.startswith(os.environ[variable])


if __name__ == "__main__":
    with open(os.environ["PRETEND_CALLS"], "a", encoding="utf-8") as calls:
        calls.write(" ".join(sys.argv[1:]) + "\n")
    sys.exit(answer(sys.argv[1], sys.argv[2:]))
