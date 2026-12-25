"""The alliance, as a pattern sees it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Alliance:
    """Our alliance in this match."""

    name: str | None  # "red", "blue", or None when it isn't known yet.
    color: tuple  # The alliance color, or a dim white when it isn't known yet.


ALLIANCES = {
    "red": Alliance("red", (255, 0, 0)),
    "blue": Alliance("blue", (0, 0, 255)),
    None: Alliance(None, (64, 64, 64)),
}
