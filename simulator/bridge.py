"""Connects the web page to the engine. This file runs only in the browser."""

import json
from functools import wraps
from pathlib import Path

from engine import Engine, Mistake, Season, load_layout, load_modes, load_pattern, pattern_path
from engine.limits import MAX_AMPS, MAX_BRIGHTNESS

ROOT = Path(__file__).parents[1]
SEASON = ROOT / "season"

_engine = None
_sources = {}  # The source of each pattern that the engine has now.


def _answer(function):
    """Send the result to the page as JSON, or say what is wrong with the season."""

    @wraps(function)
    def answer(*args):
        try:
            return json.dumps(function(*args))
        except Mistake as mistake:
            return json.dumps({"failure": str(mistake)})

    return answer


@_answer
def pattern_files():
    """List the pattern files the page must fetch, one for each mode."""
    return [_path_in_repo(mode) for mode in load_modes(SEASON)]


@_answer
def start():
    """Start the engine. Give the page each mode with its pattern, the sections and the limits."""
    global _engine
    _engine = Engine(Season(load_modes(SEASON), load_layout(SEASON), patterns={}))
    patterns = [
        {
            "mode": mode,
            "path": _path_in_repo(mode),
            "source": pattern_path(SEASON, mode).read_text(encoding="utf-8"),
        }
        for mode in _engine.season.modes
    ]
    return {
        "patterns": patterns,
        "layout": _engine.season.layout,
        "limits": {"brightness": MAX_BRIGHTNESS, "amps": MAX_AMPS},
    }


@_answer
def draw(request):
    """Draw one frame, with the pattern as the student has it now."""
    request = json.loads(request)
    source = request.pop("source")  # None if the page doesn't need the pattern.
    if request.pop("sectionTest"):
        return vars(_engine.draw_section_test())
    if source is not None:
        _use(request["mode"], source)
    return vars(_engine.draw(**request))


@_answer
def give_up(request):
    """Show the fallback for a pattern that stopped Python, until the mode or the source changes."""
    request = json.loads(request)
    _use(request["mode"], request["source"])
    _engine.give_up(request["mode"])
    return {}


def _path_in_repo(mode):
    """Say where a mode's pattern is, such as season/patterns/ready.py."""
    return pattern_path(SEASON, mode).relative_to(ROOT).as_posix()


def _use(mode, source):
    """Change the pattern if its source has changed. The engine then tries it again."""
    if _sources.get(mode) != source:
        pattern_path(SEASON, mode).write_text(source, encoding="utf-8")
        _engine.season.patterns[mode] = load_pattern(SEASON, mode)
        _sources[mode] = source
