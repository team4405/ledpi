"""Connects the web page to the engine. This file runs only in the browser."""

import json
import traceback
from pathlib import Path

from engine import Engine, Season, load_layout, load_modes, load_pattern, pattern_path

ROOT = Path(__file__).parents[1]
SEASON = ROOT / "season"

_engine = None
_loaded = None  # The mode and source that the engine has now.


def pattern_files():
    """List the pattern files the page must fetch, one for each mode."""
    paths = [pattern_path(SEASON, mode) for mode in load_modes(SEASON)]
    return json.dumps([path.relative_to(ROOT).as_posix() for path in paths])


def describe():
    """Give the page each mode with its pattern, and the sections to draw.

    This doesn't run the patterns, so the page opens even if one has a mistake.
    """
    patterns = [
        {"mode": mode, "source": pattern_path(SEASON, mode).read_text(encoding="utf-8")}
        for mode in load_modes(SEASON)
    ]
    return json.dumps({"patterns": patterns, "layout": load_layout(SEASON)})


def draw(request):
    """Draw one frame with the pattern as the student has it now."""
    request = json.loads(request)
    source = request.pop("source")
    path = pattern_path(SEASON, request["mode"])
    try:
        _use(request["mode"], source)
        return json.dumps({"colors": _engine.draw(**request).colors})
    except BaseException as error:  # Even exit() must not stop the page.
        return json.dumps({"mistake": _explain(error, path)})


def _use(mode, source):
    """Load the pattern if the mode or its source has changed.

    Only this mode's pattern is loaded, so a mistake in another one can't stop it.
    """
    global _engine, _loaded
    if _loaded != (mode, source):
        _loaded = None
        pattern_path(SEASON, mode).write_text(source, encoding="utf-8")
        patterns = {mode: load_pattern(SEASON, mode)}
        _engine = Engine(Season([mode], load_layout(SEASON), patterns))
        _loaded = (mode, source)


def _explain(error, path):
    """Return Python's message, with only the lines from the student's file."""
    steps = traceback.extract_tb(error.__traceback__)
    own_steps = [step for step in steps if step.filename == str(path)]
    lines = traceback.format_list(own_steps) + traceback.format_exception_only(error)
    return "".join(lines)
