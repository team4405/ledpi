"""Does one task in a Python of its own. season_check/runner.py starts it.

It reads request.json in the folder it starts in, and leaves answer.json there.
"""

import json
import os
import random
import site
import traceback
import tracemalloc
from pathlib import Path

from engine import Engine, Mistake, Season
from engine.explain import explain
from engine.season import Pattern, read_layout, read_modes
from led_pi.settings import load_settings
from led_pi.worker import MOST_MEMORY, limit_memory
from season_check.flashing import count_flashes
from season_check.only_simulator import hide_the_rest
from season_check.places import check_places
from season_check.watch import Watch

# The time a pattern sees, as (start, seconds). The first part is three times the longest
# repeat in the helpers and the sample season, which is 10 seconds. The others find a
# problem that starts later or shows only sometimes, because the LED Pi can be on for hours.
# They are uneven, so a slow repeat can't hide between them for long. More would find more,
# but this check also has to be quick enough to run before every deploy.
SHORT_LOOKS = [37, 44, 58, 75, 101, 149, 227, 397, 823, 1777]
TIMES = [(0, 30), *((start, 2) for start in SHORT_LOOKS), (3600, 5)]

# The LED Pi stops a pattern that needs more than MOST_MEMORY. Every computer can find one
# that needs it at once. This counts only what Python asks for, without Python itself, so it
# stops a little earlier. It makes Python many times slower, so it ends after a second.
TOO_MUCH_MEMORY = 0.9 * MOST_MEMORY
COUNT_MEMORY_FOR = 1

# Linux can also find a pattern that needs more and more. The room is for the frames that
# this check keeps.
ROOM = 100 * 1024 * 1024

# How many moments to look at in each second. They are uneven, so a pattern can't flash
# in step with them. The longest gap is 2 / 100 of a second, so any color that stays
# that long is seen.
MOMENTS = 100


def modes(watch, season):
    """Read the mode list."""
    hide_the_rest()
    with watch:
        names, mistake = read_modes(season)
    return {"items": names, "mistake": mistake and str(mistake)}


def layout(watch, season):
    """Read the layout. Patterns need only each section's name and length."""
    with watch:
        sections, mistake = read_layout(season)
    if mistake:
        return {"items": None, "mistake": str(mistake)}
    try:
        check_places(sections)
    except Mistake as problem:
        mistake = explain(problem, Path(season) / "layout.py", "The layout")
    items = [{"name": part["name"], "leds": part["leds"]} for part in sections]
    return {"items": items, "mistake": mistake}


def settings(watch, season):
    """Read the settings. The check needs only what is wrong with them."""
    mistake = None
    with watch:
        try:
            load_settings(season)
        except Mistake as problem:
            mistake = str(problem)
    return {"items": None, "mistake": mistake}


class OutOfMemory(BaseException):
    """A pattern used too much memory. The engine explains an Exception, but not this one."""


class WatchedPattern(Pattern):
    """A pattern that is stopped if it takes too long, or too much memory.

    The engine's own time doesn't count.
    """

    def __init__(self, path, watch):
        super().__init__(path)
        self._watch = watch

    def draw(self, strip, alliance, time):
        with self._watch:
            super().draw(strip, alliance, time)
        if tracemalloc.get_traced_memory()[1] > TOO_MUCH_MEMORY:  # The most until now.
            raise OutOfMemory
        if time >= COUNT_MEMORY_FOR:
            tracemalloc.stop()  # After this, the most is 0.


def pattern(watch, path, mode, layout, alliance):
    """Draw one pattern for one alliance."""
    hide_the_rest()
    limit_memory(MOST_MEMORY + ROOM)
    tracemalloc.start()
    engine = Engine(Season([mode], layout, {mode: WatchedPattern(Path(path), watch)}))
    request = {"mode": mode, "alliance": alliance, "connected": True}
    return draw_all(watch, engine, request)


def built_in(watch, name, layout, alliance):
    """Draw a pattern that students don't write, or the fallback."""
    engine = Engine(Season(["CRASHED"], layout, {"CRASHED": object()}))
    engine.give_up("CRASHED")
    shown_for = {
        "no_connection": {"mode": None, "connected": False},
        "unknown_mode": {"mode": "NOT_IN_THE_LIST", "connected": True},
        "fallback": {"mode": "CRASHED", "connected": True},
    }
    return draw_all(watch, engine, {**shown_for[name], "alliance": alliance})


def draw_all(watch, engine, request):
    """Ask the engine for the same thing at every moment, and say what went wrong."""
    mistakes = {}
    flashes = {}  # The most flashes in one second, for each section.
    needed_amps = 0  # The most that a dimmed frame needed.
    for start, seconds in TIMES:
        times, frames = [], []
        same_colors = {}  # Keeps one copy of each color, to use much less memory.
        for second in range(start, start + seconds):
            watch.next_second()
            for time in moments(second):
                frame = engine.draw(**request, time=time)
                if frame.error and frame.error.endswith("MemoryError"):
                    raise OutOfMemory
                if frame.error:
                    # One message for each line. Its first line says where it is.
                    place = frame.error.splitlines()[0]
                    mistakes.setdefault(place, {"text": frame.error, "time": time})
                    # Try again in the next second, as when the mode changes. So this
                    # finds a mistake on another line too.
                    engine = Engine(engine.season)
                    break
                if frame.dimmed:
                    needed_amps = max(needed_amps, frame.needed_amps)
                times.append(time)
                frames.append([same_colors.setdefault(color, color) for color in frame.colors])
        add_flashes(flashes, engine.season.layout, times, frames)
    return {"mistakes": list(mistakes.values()), "flashes": flashes, "needed_amps": needed_amps}


def add_flashes(flashes, layout, times, frames):
    """Add the most flashes in one second for each section that flashes in these frames."""
    leds = list(zip(*frames))  # Each LED's color at every moment.
    first = 0
    for section in layout:
        end = first + section["leds"]
        # Many LEDs do the same thing, so look at each different one only once.
        most = max((count_flashes(times, colors) for colors in set(leds[first:end])), default=0)
        flashes[section["name"]] = max(most, flashes.get(section["name"], 0))
        first = end


def moments(second):
    """Return the times to draw in this second. The first is exactly on the second."""
    uneven = random.Random(second)
    return [float(second)] + [second + (n + uneven.random()) / MOMENTS for n in range(1, MOMENTS)]


TASKS = {
    "modes": modes,
    "layout": layout,
    "settings": settings,
    "pattern": pattern,
    "built_in": built_in,
}

if __name__ == "__main__":
    folder = Path.cwd()  # A pattern can change it.
    request = json.loads((folder / "request.json").read_text())
    watch = Watch(open(folder / "stuck.txt", "w"))
    site.setquit()  # Without packages, Python leaves out exit(). The LED Pi has it.
    random.seed(0)  # So a pattern with random colors gets the same answer every time.
    try:
        answer = TASKS[request.pop("task")](watch, **request)
    except (OutOfMemory, MemoryError):
        answer = {"out_of_memory": True}
    except Exception:  # The engine explains mistakes in a season, so this one is ours.
        answer = {"bug": traceback.format_exc()}
    (folder / "unfinished.json").write_text(json.dumps(answer))
    (folder / "unfinished.json").replace(folder / "answer.json")
    os._exit(0)  # Don't wait for anything that a pattern started.
