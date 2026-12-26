"""The layout: the strip's sections, in wiring order.

Patterns draw on a section by its name. "leds" is how many LEDs it has.

The rest is the section's place in the drawing. The places here are a sample
arrangement. Each season changes them to match its robot.

The drawing shows the robot from above, with its front at the top. A place is
made of points. A point is (right, up), as on a graph. Any unit works, because
the drawing is scaled to fit.

- A line has a "start" and an "end". Its first LED is at the start.
- A ring has a "center" and a "radius". Its first LED is at the top, and the
  others follow clockwise.

Use only plain numbers and text here. This file is read, but no code in it runs.
"""

LAYOUT = [
    {"name": "ring", "leds": 16, "center": (50, 65), "radius": 12},
    {"name": "left", "leds": 43, "start": (0, 0), "end": (0, 100)},
    {"name": "right", "leds": 43, "start": (100, 0), "end": (100, 100)},
    {"name": "sponsor", "leds": 24, "start": (20, 0), "end": (80, 0)},
]
