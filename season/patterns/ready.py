"""READY: solid green on both sides."""

# A color is (red, green, blue). Each number goes from 0 to 255.
COLOR = (0, 255, 0)


def draw(strip, alliance, time):
    strip["left"].fill(COLOR)
    strip["right"].fill(COLOR)
