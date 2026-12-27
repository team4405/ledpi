"""Puts this copy of the code on the LED Pi, without internet.

Mac or Linux:  python3 deploy.py NAME@ledpi.local
Windows:       py deploy.py NAME@ledpi.local

NAME is your username on the LED Pi. It checks the season first. If the new version doesn't
start, the last good one runs again. docs/deploy.md has every step.
"""

import argparse
import sys

from led_pi.needs import check_python

check_python()

import subprocess
import tempfile
from pathlib import Path

from deploying.code import CantSend, Code
from deploying.connection import NO_CONNECTION, STOPPED, Connection, find_ssh

REPO = Path(__file__).resolve().parent

# What to do when only the LED Pi knows how the deploy ended.
ASK_LATER = (
    "To see which version the LED Pi has, wait 2 minutes. Then run this command again with "
    "--show-version at the end."
)


def read_options():
    parser = argparse.ArgumentParser(
        description="Puts this copy of the code on the LED Pi.",
        epilog="docs/deploy.md has every step.",
    )
    parser.add_argument(
        "address",
        metavar="NAME@ADDRESS",
        help="your username on the LED Pi and its address, such as NAME@ledpi.local",
    )
    parser.add_argument(
        "--show-version", action="store_true", help="only say which version the LED Pi has"
    )
    return parser.parse_args()


def check(code):
    """Run the same check as check.py, on the same files that the LED Pi gets."""
    with tempfile.TemporaryDirectory(prefix="ledpi-", ignore_cleanup_errors=True) as folder:
        code.write_to(folder)
        done = subprocess.run([sys.executable, "-B", str(Path(folder) / "check.py")])
    if done.returncode:
        sys.exit("\nNothing was copied. The LED Pi still has the version from before.")


def connect(address):
    ssh = find_ssh()
    if not ssh:
        sys.exit(
            "This laptop has no ssh command, and the deploy needs it.\n"
            "On Windows, open Settings, search for 'optional features' and add OpenSSH Client.\n"
            "Then open a new terminal and try again."
        )
    return Connection(ssh, address)


def show_version(connection):
    result = connection.show_version()
    if result == NO_CONNECTION:
        sys.exit(explain_no_connection())
    return result


def explain_no_connection():
    return (
        "\nThis laptop can't connect to the LED Pi. The line above says why.\n"
        "Check that the LED Pi is on, that both are on the same network, and that the "
        "username and the address are right."
    )


def explain_stop(connection):
    """Return what to say after Ctrl+C during a deploy.

    It can reach the LED Pi, this program or both. The LED Pi says what it does then, but not
    always, and this program can't read it. So this must fit with whatever it said.
    """
    if not connection.has_connected:
        return "\nThis command was stopped. This deploy changed nothing on the LED Pi."
    return f"\nThis laptop doesn't follow the deploy any more.\n{ASK_LATER}"


def deploy(connection):
    try:
        code = Code(REPO)
    except CantSend as problem:
        sys.exit(str(problem))
    check(code)
    for warning in code.warnings:
        print(f"\nWarning: {warning}")
    if code.warnings:
        print("The deploy goes on anyway. Hand the code in later, so it doesn't get lost.")

    print("\nConnecting to the LED Pi. If it asks for a password, type it and press Enter.")
    result = connection.deploy(code.pack())
    if result == STOPPED:
        sys.exit(explain_stop(connection))
    if result == NO_CONNECTION:
        if not connection.has_connected:
            sys.exit(f"{explain_no_connection()}\nThis deploy changed nothing on the LED Pi.")
        sys.exit(
            "\nThe connection ended before the deploy did. If the LED Pi was already starting "
            "the new version, it goes on by itself, and keeps that version only if it runs. "
            f"If not, nothing has changed.\n{ASK_LATER}"
        )
    return result


def main():
    options = read_options()
    # A Windows terminal can't show every character. Without line_buffering, our lines could
    # come after the ones from ssh.
    sys.stdout.reconfigure(errors="replace", line_buffering=True)
    connection = connect(options.address)
    try:
        return show_version(connection) if options.show_version else deploy(connection)
    except KeyboardInterrupt:
        if options.show_version:  # An earlier deploy may still be changing the version.
            sys.exit("\nThis command was stopped.")
        sys.exit(explain_stop(connection))


if __name__ == "__main__":
    sys.exit(main())
