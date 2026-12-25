"""What the robot sends to the LED Pi over NetworkTables.

These names are the only thing that the robot code and this repo have to agree on.
README.md and java/leds/Leds.java have them too. Change them in all three places.

Each one is a string topic. The robot is the NetworkTables server.
"""

MODE = "/LEDs/mode"  # A name from the mode list, such as "READY".
ALLIANCE = "/LEDs/alliance"  # "red" or "blue". Anything else means it isn't known yet.
MODE_LIST_VERSION = "/LEDs/modeListVersion"  # The version of the robot's mode list.
