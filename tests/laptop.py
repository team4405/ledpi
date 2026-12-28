"""Runs a Python file as on a student's laptop in the pit. The tests use it for commands.

The network is turned off: the command stops if it uses anything except this
computer's own address. Even looking up a name counts, because that can take a
long time without a network.

It also gives .js and .svg files the wrong type, as some Windows laptops do. And Ctrl+C
stops the command, even if the tests run in the background, where Ctrl+C is ignored.
"""

import mimetypes
import os
import runpy
import signal
import sys

USES_AN_ADDRESS = {"socket.bind", "socket.connect", "socket.sendto"}
LOOKS_UP_A_NAME = {
    "socket.getaddrinfo",
    "socket.gethostbyaddr",
    "socket.gethostbyname",
    "socket.getnameinfo",
}


def stop_at_the_network(event, details):
    if event in LOOKS_UP_A_NAME or (
        event in USES_AN_ADDRESS and details[1][0] != "127.0.0.1"
    ):
        print(f"The command used the network: {event} {details[1:]}", flush=True)
        os._exit(1)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.default_int_handler)
    for ending in [".js", ".svg"]:
        mimetypes.add_type("text/plain", ending)
    sys.addaudithook(stop_at_the_network)
    sys.argv = sys.argv[1:]
    sys.path[0] = os.path.dirname(sys.argv[0])  # Where Python looks when it runs a file.
    runpy.run_path(sys.argv[0], run_name="__main__")
