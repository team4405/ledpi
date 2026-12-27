"""Stands in for ssh. It runs the command on the pretend LED Pi of tests/pretend_led_pi.py.

As the real one does, it passes a port of the LED Pi on to a port of the laptop, and it ends
what it started when the connection drops. It never asks for a password, and it uses no
network.

PRETEND_SSH:         "refuses" if it can't connect, or "asks" if it waits for a password
PRETEND_SSH_CUT:     how much of the code arrives before the connection drops, in bytes
"""

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

NO_CONNECTION = 255


def pass_on(server, port, most, dropped):
    """Give the LED Pi what the laptop sends, but not more than this many bytes."""
    client, _ = server.accept()
    with client, socket.create_connection(("127.0.0.1", port)) as laptop:
        while data := laptop.recv(1024):
            client.sendall(data[:most])
            most -= len(data)
            if most <= 0:
                dropped.set()
                time.sleep(30)  # The LED Pi doesn't notice it by itself. It just hears nothing.


def main():
    options = sys.argv[1:]
    with open(os.environ["PRETEND_SSH_CALLS"], "a", encoding="utf-8") as calls:
        calls.write(json.dumps(options) + "\n")
    if os.environ["PRETEND_SSH"] == "refuses":
        print("ssh: connect to host ledpi.local port 22: No route to host", file=sys.stderr)
        return NO_CONNECTION
    if os.environ["PRETEND_SSH"] == "asks":
        time.sleep(60)
        return NO_CONNECTION
    dropped = threading.Event()
    if "-R" in options:
        _, port, _, laptop_port = options[options.index("-R") + 1].split(":")
        server = socket.create_server(("127.0.0.1", int(port)))
        most = int(os.environ["PRETEND_SSH_CUT"] or 10**9)
        threading.Thread(
            target=pass_on, args=(server, int(laptop_port), most, dropped), daemon=True
        ).start()
    root = os.environ["LED_PI_ROOT"]
    remote = subprocess.Popen(
        ["bash", "-c", options[-1].replace("/opt/", f"{root}/opt/")],
        env={**os.environ, "PATH": os.environ["PRETEND_LED_PI_PATH"], "PRETEND_USER": "1000"},
        start_new_session=True,
    )

    def hang_up(*_):
        """After a Ctrl+C that ends ssh itself, the LED Pi notices only the end of the connection."""
        os.killpg(remote.pid, signal.SIGHUP)
        sys.exit(NO_CONNECTION)

    signal.signal(signal.SIGINT, hang_up)
    state = Path(os.environ["PRETEND_STATE"])
    cut, ctrl_c = state / "cut", state / "ctrl-c"
    while remote.poll() is None:
        if ctrl_c.exists():  # ssh passes it on, and it reaches every program in the terminal.
            ctrl_c.unlink()
            os.killpg(remote.pid, signal.SIGINT)
        if dropped.is_set() or cut.exists():
            os.killpg(remote.pid, signal.SIGHUP)
            remote.wait()
            cut.unlink(missing_ok=True)
            print("client_loop: send disconnect: Broken pipe", file=sys.stderr)
            return NO_CONNECTION
        time.sleep(0.02)
    # The real one returns this too if a signal ended the command.
    return NO_CONNECTION if remote.returncode < 0 else remote.returncode


if __name__ == "__main__":
    sys.exit(main())
