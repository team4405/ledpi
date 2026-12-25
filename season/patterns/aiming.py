"""AIMING: a green ring, and white moving along both sides."""

GREEN = (0, 255, 0)
WHITE = (255, 255, 255)


def draw(strip, alliance, time):
    strip["ring"].fill(GREEN)
    strip["left"].chase(WHITE, time, speed=16, length=8, gap=8)
    strip["right"].chase(WHITE, time, speed=16, length=8, gap=8)
    strip["sponsor"].fill(alliance.color)
