"""Says what is missing on this computer. It works in any Python 3, even an old one."""

import sys
from importlib.util import find_spec

# The oldest Python that can run the engine.
OLDEST_PYTHON = (3, 10)


def check_python():
    """Stop with a message that says what to do, if this Python is too old for the engine."""
    if sys.version_info < OLDEST_PYTHON:
        sys.exit(
            "This command needs Python {}.{} or newer. This is Python {}.{}.\n"
            "Get a newer one from https://www.python.org/downloads/ and try again.".format(
                *OLDEST_PYTHON, *sys.version_info[:2]
            )
        )


def check_needs():
    """The same, and also check for the package that talks to the robot."""
    check_python()
    if not find_spec("ntcore"):
        sys.exit(
            "This command needs a package named pyntcore, and this Python doesn't have it.\n"
            "README.md says how to set it up, under 'Try the LEDs on a laptop'.\n"
            "The step that gets the package is: python -m pip install -r requirements.txt"
        )
