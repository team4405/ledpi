"""Runs commands on the LED Pi with ssh, and sends it the code.

ssh and sudo ask for passwords in the terminal, and this program never sees them. It opens
only one connection for a deploy, so ssh asks at most once. That connection already carries
what a person types, so the code goes through a second channel in it: the LED Pi connects to
a port of its own, and ssh passes that on to this laptop.
"""

import random
import shutil
import socket
import subprocess
import threading
from hashlib import sha256

# What ssh returns if it can't connect, or if the connection drops.
NO_CONNECTION = 255

# What the LED Pi returns after Ctrl+C. Once ssh has connected, it passes Ctrl+C on to the LED Pi,
# and this laptop doesn't notice it.
STOPPED = 130

# These notice within about 15 seconds that the LED Pi is gone.
OPTIONS = [
    "-o", "ConnectTimeout=10", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3"
]

# The LED Pi runs these with Bash, as one line. They have no quotes, because each system has
# its own way to pass those on. {port} and {checksum} change each time.
#
# The code goes in a folder of the person who logs in. Then set_up_led_pi.sh makes root's own
# copy of it.
#
# Without the first trap, Ctrl+C could end Bash in a way that ssh returns as NO_CONNECTION.
DEPLOY = r"""
set -e;
trap exit\ {stopped} INT;
folder=$(mktemp -d ${{TMPDIR:-/tmp}}/ledpi.XXXXXX);
trap rm\ -rf\ $folder EXIT;
cd $folder;
cat </dev/tcp/127.0.0.1/{port} >code.tar.gz;
test $(sha256sum <code.tar.gz | cut -c 1-64) = {checksum}
 || {{ echo The code did not arrive complete. Nothing has changed. Try again.; exit 1; }};
tar -xzf code.tar.gz;
sudo bash $folder/set_up_led_pi.sh --deploy
"""
SHOW_VERSION = r"""
cd /opt/ledpi/current/led_pi 2>/dev/null && test -e version.py
 || {{ echo This LED Pi has no version that it can show. Deploy once.; exit 1; }};
python3 -I -B version.py /opt/ledpi/current;
if systemctl is-active --quiet ledpi; then echo The program is running.;
else echo The program is not running.; fi
"""


class Connection:
    def __init__(self, ssh, address):
        self._ssh = ssh
        self._address = address
        self.has_connected = False  # True once the LED Pi has asked for the code.

    def show_version(self):
        """Return ssh's exit code, which is also the one of the command on the LED Pi."""
        return self._run([], SHOW_VERSION.format())

    def deploy(self, code):
        """Send the bytes of the code, and run the step on the LED Pi. Return the exit code."""
        port = random.randrange(20000, 30000)  # On the LED Pi, where these are usually free.
        with socket.create_server(("127.0.0.1", 0)) as server:
            threading.Thread(target=self._give, args=(server, code), daemon=True).start()
            back = f"127.0.0.1:{port}:127.0.0.1:{server.getsockname()[1]}"
            return self._run(
                # -t gives sudo a terminal, so it can ask for a password.
                ["-t", "-o", "ExitOnForwardFailure=yes", "-R", back],
                DEPLOY.format(port=port, checksum=sha256(code).hexdigest(), stopped=STOPPED),
            )

    def _give(self, server, code):
        """Give the code to whoever connects. It isn't a secret, and the LED Pi checks it."""
        while True:
            try:
                client, _ = server.accept()
            except OSError:
                return  # The deploy is over.
            self.has_connected = True
            with client:
                try:
                    client.sendall(code)
                except OSError:
                    pass  # The connection dropped, and ssh says so.

    def _run(self, options, command):
        command = f"bash -c '{' '.join(command.split())}'"
        return subprocess.run([self._ssh, *OPTIONS, *options, self._address, command]).returncode


def find_ssh():
    """Return the ssh command, or None if this laptop has none."""
    return shutil.which("ssh")
