"""Connects the web page to the engine. This file runs only in the browser."""

import json
import traceback
from pathlib import Path

from engine import Engine, load_layout, load_modes, load_season, pattern_path

ROOT = Path(__file__).parents[1]
SEASON = ROOT / "season"

_engine = None


def pattern_files():
    """List the pattern files the page must fetch, one for each mode."""
    paths = [pattern_path(SEASON, mode) for mode in load_modes(SEASON)]
    return json.dumps([path.relative_to(ROOT).as_posix() for path in paths])


def describe():
    """Tell the page which pattern to edit and which sections to draw.

    This doesn't run the pattern, so the page opens even if it has a mistake.
    """
    mode = load_modes(SEASON)[0]
    source = pattern_path(SEASON, mode).read_text(encoding="utf-8")
    return json.dumps({"mode": mode, "source": source, "layout": load_layout(SEASON)})


def draw(request):
    """Draw one frame with the pattern as the student has it now."""
    request = json.loads(request)
    source = request.pop("source")
    path = pattern_path(SEASON, request["mode"])
    try:
        _use(path, source)
        return json.dumps({"colors": _engine.draw(**request).colors})
    except BaseException as error:  # Even exit() must not stop the page.
        return json.dumps({"mistake": _explain(error, path)})


def _use(path, source):
    """Load the season again if the pattern has changed."""
    global _engine
    if _engine is None or path.read_text(encoding="utf-8") != source:
        _engine = None
        path.write_text(source, encoding="utf-8")
        _engine = Engine(load_season(SEASON))


def _explain(error, path):
    """Return Python's message, with only the lines from the student's file."""
    steps = traceback.extract_tb(error.__traceback__)
    own_steps = [step for step in steps if step.filename == str(path)]
    lines = traceback.format_list(own_steps) + traceback.format_exception_only(error)
    return "".join(lines)
