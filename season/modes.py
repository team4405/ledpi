"""The mode list: every mode the robot code can ask for.

Each mode has one pattern, in a file with the same name in small letters.
READY's pattern is patterns/ready.py.

After you change this list, run make_java.py. The robot code has a copy of the list.
"""

MODES = [
    "DISABLED",
    "AUTO",
    "TELEOP",
    "AIMING",
    "READY",
    "LOW_BATTERY",
]
