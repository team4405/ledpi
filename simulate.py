"""Opens the simulator from this copy of the repo, without internet.

Mac:      python3 simulate.py
Windows:  py simulate.py

It only gives the browser the files in this folder. It has nothing to install, and
only this computer can use it.
"""

import argparse
import errno
import os
import sys

# The oldest Python that our checks start this file with. It is the one that comes with
# Apple's developer tools, so many Macs already have it.
OLDEST_PYTHON = (3, 9)

if sys.version_info < OLDEST_PYTHON:
    sys.exit(
        "The simulator needs Python {}.{} or newer. This is Python {}.{}.\n"
        "Get a newer one from https://www.python.org/downloads/ and try again.".format(
            *OLDEST_PYTHON, *sys.version_info[:2]
        )
    )

import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer

REPO = Path(__file__).resolve().parent
ADDRESS = "127.0.0.1"  # This computer. Others on the same network can't connect.
PORT = 8000


class FileHandler(SimpleHTTPRequestHandler):
    """Gives the browser the files in this repo, as they are right now."""

    protocol_version = "HTTP/1.1"  # Use a connection again, because the page asks often.

    # Some Windows computers have the wrong type for these. Then the page can't start, or
    # it has no logo.
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".css": "text/css",
        ".html": "text/html",
        ".js": "text/javascript",
        ".json": "application/json",
        ".mjs": "text/javascript",
        ".svg": "image/svg+xml",
        ".wasm": "application/wasm",
    }

    def end_headers(self):
        # Without this, the browser can keep an old copy of a file that has changed.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass  # The page asks for the pattern files all the time.


class Server(ThreadingHTTPServer):
    # On Windows, this would let two programs use the same port.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        # Python's own version also looks up this computer's name. That can take a
        # long time without a network.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # The page was closed.
            super().handle_error(request, client_address)


def read_port(text):
    if not (text.isdecimal() and 1024 <= int(text) <= 65535):
        raise argparse.ArgumentTypeError("Pick a number from 1024 to 65535.")
    return int(text)


def start_server(port, address):
    """Start the server, or stop with a message that says what to do."""
    try:
        return Server((ADDRESS, port), partial(FileHandler, directory=REPO))
    except OSError as problem:
        # Windows says "not allowed" for some ports that are in use.
        if problem.errno not in (errno.EADDRINUSE, errno.EACCES):
            raise
    python = "py" if os.name == "nt" else "python3"
    other_port = port + 1 if port < 65535 else PORT
    sys.exit(
        f"Another program is using port {port}.\n"
        f"The simulator may already be running. Try {address} in your browser.\n"
        "If that doesn't work, use another port:\n"
        f"    {python} simulate.py --port {other_port}\n"
        "Drafts belong to one port, so you won't see the drafts from the other one."
    )


def main():
    parser = argparse.ArgumentParser(description="Opens the simulator from this copy of the repo.")
    parser.add_argument(
        "--port", type=read_port, default=PORT, help=f"use another port than {PORT}"
    )
    port = parser.parse_args().port
    address = f"http://{ADDRESS}:{port}/simulator/"

    with start_server(port, address) as server:
        print(
            f"The simulator is at {address}\n"
            "It opens in your browser. If it doesn't, copy that address into your browser.\n"
            "Keep this window open. To stop the simulator, press Ctrl+C.",
            flush=True,
        )
        try:
            webbrowser.open(address)
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nThe simulator has stopped.")


if __name__ == "__main__":
    main()
