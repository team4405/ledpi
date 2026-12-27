"""Counts how many times an LED flashes in one second.

One flash is two clear changes, such as on and off again. A change is clear if either
of these is true. Both look at the color the strip really shows, inside the limits.

- It turns back: the LED's red, green, blue or brightness goes up and then down again,
  or down and then up, by at least TURN. So on and off, red and blue, and a quick pulse
  all count. A fade or a rainbow turns back too, but only a few times in each trip.
- It jumps: the red, green or blue moves at least JUMP away without a stop, in one step or
  in a fade. So one color after another counts, even if none of them comes back soon. A
  fade that keeps going the same way is one jump, however far it goes.

The five counts (red, green, blue, brightness and jumps) stay apart, and the highest one
is the answer. So a slow change from red to blue is one change, not two.

An LED flashes too fast if it starts one flash more than the limit less than a second
after it started the first. The limit is MAX_FLASHES_PER_SECOND in engine/limits.py.
"""

from math import hypot

from engine.limits import MAX_BRIGHTNESS

BRIGHTEST = 255 * MAX_BRIGHTNESS  # The most that the strip shows for red, green or blue.

# 10% is also the smallest change that counts as a flash in the web's accessibility
# guidelines (WCAG 2.2, "general flash").
TURN = 0.1 * BRIGHTEST

# Enough to see a new color. A smooth rainbow has six of these in each trip.
JUMP = 0.25 * BRIGHTEST

# A color that stays the same for longer than this, in seconds, has stopped moving. So the
# next jump is a new one, even if it goes the same way. It has to be longer than a frame on
# the LED Pi, which takes 0.02 seconds. Else a fade in small steps would seem to stop at some
# of them, and count as many jumps.
PAUSE = 0.03


def count_flashes(times, colors):
    """Return the most flashes that one LED starts in any one second.

    times: the moments, in order.
    colors: the LED's color at each moment.
    """
    if len(set(colors)) < 2:
        return 0
    brightness = [sum(color) / 3 for color in colors]
    counts = [_find_turns(times, part) for part in [*zip(*colors), brightness]]
    changes = max(_most_in_one_second(found) for found in [*counts, _find_jumps(times, colors)])
    return (changes + 1) // 2


def _find_turns(times, values):
    """Return each clear change up or down, as the moments when it begins and when it is clear."""
    turns = []
    if max(values) - min(values) < TURN:
        return turns
    lowest = highest = values[0]  # Since the last turn.
    low_time = high_time = times[0]  # The last moment at each.
    went = None
    for time, value in zip(times, values):
        if value <= lowest:
            lowest, low_time = value, time
        if value >= highest:
            highest, high_time = value, time
        if went != "up" and value - lowest >= TURN:
            change = (low_time, time)
            highest, high_time = value, time
            now = "up"
        elif went != "down" and highest - value >= TURN:
            change = (high_time, time)
            lowest, low_time = value, time
            now = "down"
        else:
            continue
        if went:  # The first change isn't a turn, because nothing went the other way yet.
            turns.append(change)
        went = now
    return turns


def _find_jumps(times, colors):
    """Return each jump to another color, as the moments when it begins and when it is clear.

    A quick fade can take many steps the same way. They are one jump, and it is clear when
    the steps together are big enough.
    """
    jumps = []
    start = colors[0]  # The color when it began to move this way.
    began = moved = times[0]  # When it began to move this way, and when it last moved.
    counted = True  # False until this move is big enough.
    for place in range(1, len(colors)):
        color, last = colors[place], colors[place - 1]
        if color == last:
            continue
        before, now = times[place - 1], times[place]
        # Compare with the whole move until now. "The same way" is less than 60 degrees
        # apart, because one step can hold the end of a fade and the start of the next.
        so_far = [new - old for new, old in zip(last, start)]
        step = [new - old for new, old in zip(color, last)]
        both = sum(new * old for new, old in zip(step, so_far))
        same_way = both > 0.5 * hypot(*step) * hypot(*so_far)
        if not same_way or before - moved > PAUSE:
            start, began = last, before
            counted = before == times[0]  # Leave out one that may have begun before that.
        moved = now
        if not counted and max(abs(new - old) for new, old in zip(color, start)) >= JUMP:
            jumps.append((began, now))
            counted = True
    return jumps


def _most_in_one_second(changes):
    """Return the most changes that surely fit in less than one second.

    A change happens somewhere between its two moments. This measures from the earlier
    moment of the first change to the later one of the last, so a pattern that flashes
    exactly as often as the limit is never over it.
    """
    most = first = 0
    for last, (_, after) in enumerate(changes):
        # A slow change can take more than a second by itself, and then none fit.
        while first <= last and after - changes[first][0] >= 1:
            first += 1
        most = max(most, last - first + 1)
    return most
