"""Acts as the robot, so you can try the LEDs without one.

    python pretend_robot.py

Type a mode or an alliance, and it sends that to the LED Pi program (run_leds.py) over
NetworkTables, as the robot code does. To stop it, type quit or press Ctrl+C.
"""

import argparse
import socket
import sys
from pathlib import Path

from led_pi.needs import check_needs

check_needs()

import ntcore

from engine import Mistake, load_modes
from led_pi import topics
from led_pi.mode_list import find_version
from led_pi.settings import ROBOT_PORT

SEASON = Path(__file__).resolve().parent / "season"
ALLIANCES = ["red", "blue", "unknown"]


def start_server(address, port):
    """Start the NetworkTables server, or stop with a message that says what to do."""
    try:
        socket.create_server((address, port)).close()  # ntcore doesn't say if this fails.
    except OSError:
        sys.exit(
            f"Another program is using port {port}. It may be another pretend robot.\n"
            "Stop that one first."
        )
    network = ntcore.NetworkTableInstance.create()
    network.startServer(persist_filename="", listen_address=address, port3=0, port4=port)
    return network


def find_mode(text, modes):
    """Return the mode that someone means by a number or a name."""
    if text.isdecimal() and 1 <= int(text) <= len(modes):
        return modes[int(text) - 1]
    by_small_letters = {mode.lower(): mode for mode in modes}
    return by_small_letters.get(text.lower(), text)


def main():
    parser = argparse.ArgumentParser(description="Acts as the robot, to try the LEDs.")
    parser.add_argument(
        "--share", action="store_true", help="let an LED Pi on the same network connect too"
    )
    parser.add_argument(
        "--port", type=int, default=ROBOT_PORT, help=f"use another port than {ROBOT_PORT}"
    )
    options = parser.parse_args()
    try:
        modes = load_modes(SEASON)
    except Mistake as mistake:
        sys.exit(str(mistake))

    network = start_server("" if options.share else "127.0.0.1", options.port)
    send_mode, send_alliance, send_version = [
        network.getStringTopic(name).publish().set
        for name in (topics.MODE, topics.ALLIANCE, topics.MODE_LIST_VERSION)
    ]
    send_version(find_version(modes))

    print("The pretend robot is running. Type a number or a name, then press Enter.\n")
    for number, mode in enumerate(modes, start=1):
        print(f"  {number:2}  {mode}")
    print("\n  red, blue or unknown changes the alliance.")
    print("  Any other name is sent as a mode that isn't in the mode list.")
    print("  quit stops the robot.\n")

    mode, alliance = None, "unknown"
    while True:
        print(f"Mode: {mode or 'none yet'}. Alliance: {alliance}.")
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() == "quit":
            break
        if text.lower() in ALLIANCES:
            alliance = text.lower()
            send_alliance(alliance)
        elif text:
            mode = find_mode(text, modes)
            send_mode(mode)
        network.flush()
    network.stopServer()
    print("\nThe pretend robot has stopped.")


if __name__ == "__main__":
    main()
