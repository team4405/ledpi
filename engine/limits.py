"""The limits on brightness, current and flashing. Only a mentor changes this file.

The limits keep people and hardware safe. The engine applies the brightness and
current limits to every frame after the pattern has drawn, so they are not part of
any pattern. The flashing limit is different: check.py finds a pattern that breaks it.

If you change a number, change it in README.md too. The help in simulator/index.html
has the limits on current and flashing, and a test fails until you change them there.
The tests that use a number fail until you update them. Most are in
tests/test_limits.py and tests/test_simulator.py, and the brightness is also in
tests/test_engine.py and tests/test_built_in_patterns.py. The flashing limit is in
tests/test_check.py.
"""

# The brightest an LED may be. 1 is full brightness, so 0.5 is 50%.
MAX_BRIGHTNESS = 0.5

# The most current the whole strip may use, in amps. The engine estimates it.
# This number is a placeholder until the bench test.
MAX_AMPS = 2

# The most times any LED may flash in one second. One flash is two clear changes, such as
# on and off again. season_check/flashing.py says exactly what counts.
MAX_FLASHES_PER_SECOND = 5
