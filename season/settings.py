"""The LED Pi's settings: where the robot is, and how the strip works.

The simulator doesn't use them. Ask a mentor before you change one.
"""

# The address of the robot's main computer. For team 4405, it is 10.44.5.2.
# On a laptop, "python run_leds.py --robot ..." uses another one without a change here.
ROBOT_ADDRESS = "10.44.5.2"

# The LED Pi's pin that sends the colors to the strip. This is its GPIO number: 12, 18 or 21.
DATA_PIN = 18

# The kind of chip in the strip's LEDs: "WS2811", "WS2812", "SK6812", or "SK6812W" for an
# SK6812 that also has a white light.
CHIP = "WS2812"

# The order in which the strip expects red, green and blue. If red and green are swapped
# on the real strip, change this. The section test shows a color that you know.
COLOR_ORDER = "GRB"
