"""Runs a Python file as if by root, and prints what happens in which order.

Nothing here really changes the user. It shows when the LED Pi program would, and whether
that is before it starts another Python and before it uses the network.
"""

import os
import runpy
import sys

import ntcore

user = 0


def become(number):
    global user
    user = number
    print(f"setuid {number}", flush=True)


def tell(event, details):
    if event == "subprocess.Popen":
        print(f"Started another Python as user {user}.", flush=True)


class Network:
    """In place of ntcore.NetworkTableInstance."""

    destroy = ntcore.NetworkTableInstance.destroy
    real = ntcore.NetworkTableInstance

    @classmethod
    def create(cls):
        print(f"Used the network as user {user}.", flush=True)
        return cls.real.create()


if __name__ == "__main__":
    os.geteuid = lambda: user
    os.setgroups = lambda groups: print(f"setgroups {groups}", flush=True)
    os.setgid = lambda number: print(f"setgid {number}", flush=True)
    os.setuid = become
    ntcore.NetworkTableInstance = Network
    sys.addaudithook(tell)
    sys.argv = sys.argv[1:]
    sys.path[0] = os.path.dirname(sys.argv[0])
    runpy.run_path(sys.argv[0], run_name="__main__")
