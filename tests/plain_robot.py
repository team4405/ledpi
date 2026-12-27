"""Acts as a robot that sends only what a test types, such as "mode READY".

pretend_robot.py always sends the right version of the mode list. This one can send another
version, or none, as robot code that someone wrote without Leds.java.

It gets a port. The first word of each line that it reads is mode, alliance or version, and
the rest is the value.
"""

import sys
from pathlib import Path

import ntcore

sys.path[0] = str(Path(__file__).parents[1])
from led_pi import topics

network = ntcore.NetworkTableInstance.create()
network.startServer(
    persist_filename="", listen_address="127.0.0.1", port3=0, port4=int(sys.argv[1])
)
names = {"mode": topics.MODE, "alliance": topics.ALLIANCE, "version": topics.MODE_LIST_VERSION}
publishers = {}  # A topic starts to exist with its first value.
for line in sys.stdin:
    name, value = line.split()
    if name not in publishers:
        publishers[name] = network.getStringTopic(names[name]).publish()
    publishers[name].set(value)
    network.flush()
