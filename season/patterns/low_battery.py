"""LOW_BATTERY: a slow orange pulse on the whole strip."""

ORANGE = (255, 90, 0)


def draw(strip, alliance, time):
    strip.pulse(ORANGE, time, seconds=3)
