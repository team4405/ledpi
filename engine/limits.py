"""The limits that no pattern can break. Only a mentor changes this file.

The limits keep people and hardware safe. The engine applies them to every
frame after the pattern has drawn, so they are not part of any pattern.

If you change a number, change it in README.md too. The tests that use it fail
until you update them. Most are in tests/test_limits.py and tests/test_simulator.py,
and the brightness is also in tests/test_engine.py and tests/test_built_in_patterns.py.
"""

# The brightest an LED may be. 1 is full brightness, so 0.5 is 50%.
MAX_BRIGHTNESS = 0.5

# The most current the whole strip may use, in amps. The engine estimates it.
# This number is a placeholder until the bench test.
MAX_AMPS = 2
