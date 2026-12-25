"""Acts as a robot with the 2027 control system. test_led_pi.py runs it in .venv-2027.

The 2027 version of NetworkTables can't be installed next to the one for the LED Pi, and
its Python names are different, so pretend_robot.py can't do this.

It gets a port, a mode and an alliance, and sends the same mode until it is stopped.
"""

import importlib.metadata
import sys
from pathlib import Path

import ntcore

sys.path[0] = str(Path(__file__).parents[1])
from led_pi import topics

port, mode, alliance = int(sys.argv[1]), sys.argv[2], sys.argv[3]
network = ntcore.NetworkTableInstance.create()
network.start_server(persist_filename="", listen_address="127.0.0.1", port=port)
publishers = []
for name, value in [(topics.MODE, mode), (topics.ALLIANCE, alliance)]:
    publishers.append(network.get_string_topic(name).publish())
    publishers[-1].set(value)
print(f"NetworkTables {importlib.metadata.version('pyntcore')}")
sys.stdin.read()
