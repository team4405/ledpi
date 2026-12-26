"""Finds every problem in a season."""

import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from math import ceil
from pathlib import Path

from engine import built_in, pattern_path
from engine.limits import MAX_AMPS, MAX_FLASHES_PER_SECOND
from season_check.java_file import check_java_file
from season_check.names import check_names, check_patterns
from season_check.problem import Problem
from season_check.runner import OutOfMemory, Stopped, Stuck, run

ALLIANCES = {"red": "is red", "blue": "is blue", None: "isn't known yet"}

# What students don't write: its name in engine/built_in.py, and the alliances that change
# how it looks. The section test isn't here, because it never moves.
BUILT_IN = {
    "The 'no connection' pattern": ("no_connection", [None]),
    "The 'unknown mode' pattern": ("unknown_mode", [None]),
    "The fallback": ("fallback", ALLIANCES),
}


@dataclass
class Found:
    """One mistake in a pattern."""

    line: int | None
    time: float  # When it first happens.
    alliances: list  # The alliances that have it.


def check_season(folder):
    """Return every Problem in the season in this folder. An empty list means all is well."""
    folder = Path(folder).absolute()
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        try:
            return _find_problems(folder, pool)
        except KeyboardInterrupt:
            pool.shutdown(cancel_futures=True)
            raise


def read_mode_list(folder):
    """Return the names in the mode list, and every Problem with it.

    The names are None if the file can't be read.
    """
    folder = Path(folder).absolute()
    modes, problem = _read_list(folder, "modes", "modes.py", "The mode list")
    problems = [problem] if problem else []
    if modes or not problem:
        problems += check_names(folder, modes)
    return modes, problems


def _find_problems(folder, pool):
    lists = [
        pool.submit(read_mode_list, folder),
        pool.submit(_read_list, folder, "layout", "layout.py", "The layout"),
        pool.submit(_read_list, folder, "settings", "settings.py", "The settings file"),
    ]
    (modes, problems), (layout, layout_problem), (_, settings_problem) = [
        answer.result() for answer in lists
    ]
    if not problems:  # A mode list with a problem can't make a Java file.
        problems += check_java_file(folder, modes)
    problems += [problem for problem in (layout_problem, settings_problem) if problem]

    files = sorted(
        path for path in (folder / "patterns").glob("*.py") if not path.name.startswith(".")
    )
    if modes:
        problems += check_patterns(folder, modes, files)
    if not layout:
        return problems

    # Draw every file, even one without a mode. So a mistake in the mode list can't hide
    # a mistake in a pattern.
    modes_by_file = {pattern_path(folder, mode).name: mode for mode in modes or []}
    drawings = []
    for path in files:
        mode = modes_by_file.get(path.name, path.stem.upper())
        answers = {
            alliance: pool.submit(
                run, "pattern", path=str(path), mode=mode, layout=layout, alliance=alliance
            )
            for alliance in ALLIANCES
        }
        drawings.append((path, mode, answers))
    built_in_answers = {
        owner: {
            alliance: pool.submit(run, "built_in", name=name, layout=layout, alliance=alliance)
            for alliance in alliances
        }
        for owner, (name, alliances) in BUILT_IN.items()
    }

    for path, mode, answers in drawings:
        file = f"{folder.name}/patterns/{path.name}"
        problems += _judge(file, path, f"The {mode} pattern", answers)
    for owner, answers in built_in_answers.items():
        for problem in _judge("engine/built_in.py", Path(built_in.__file__), owner, answers):
            if not problem.is_warning:  # No student can change how much current it needs.
                text = f"{problem.text}\nStudents don't write this one, so tell a mentor."
                problems.append(replace(problem, text=text))
    return problems


def _read_list(folder, task, file, owner):
    """Read one file of the season. Return its list and its Problem. Either can be None."""
    try:
        answer = run(task, season=str(folder))
        items, text = answer["items"], answer["mistake"]
        line = _find_line(text)
    except Stopped as stopped:
        items = None
        line, text = _explain_stop(stopped, folder / file, owner)
    if not text:
        return items, None
    if task == "layout" and not items:
        text += "\nThe patterns weren't drawn, because they need the layout."
    return items, Problem(f"{folder.name}/{file}", line, text)


def _judge(file, path, owner, answers):
    """Return the problems in one pattern. The same problem for two alliances is one problem.

    file: where to fix it, as the student sees it. path is the same file's whole path.
    owner: what drew this, such as "The AIMING pattern".
    answers: what will hold the worker's answer, for each alliance.
    """
    mistakes = {}  # A Found for each message.
    flashing = {}  # The sections that flash too fast, for each alliance that has one.
    dimmed = {}  # The most amps it needed, for each alliance where it was dimmed.
    for alliance, answer in answers.items():
        try:
            drawn = answer.result()
        except Stopped as stopped:
            line, text = _explain_stop(stopped, path, owner)
            found = mistakes.setdefault(text, Found(line, 0, []))
            found.line = found.line or line  # Python can't always say which line it was.
            found.alliances.append(alliance)
            continue
        for mistake in drawn["mistakes"]:
            text = mistake["text"]
            found = mistakes.setdefault(text, Found(_find_line(text), mistake["time"], []))
            found.alliances.append(alliance)
        if sections := _find_fast(drawn["flashes"]):
            flashing[alliance] = sections
        if drawn["needed_amps"]:
            dimmed[alliance] = drawn["needed_amps"]

    problems = []
    for text, found in mistakes.items():
        text += _say_which(found.alliances, answers)
        if found.time > 0:
            text += f"\nIt first happens when time is {found.time:.2f}."
        problems.append(Problem(file, found.line, text))
    if flashing:
        text = _explain_flashing(owner, flashing.values())
        problems.append(Problem(file, None, text + _say_which(flashing, answers)))
    if dimmed:
        # Rounded up, so a pattern that is just over the limit never seems to be on it.
        text = (
            f"{owner} needs {ceil(max(dimmed.values()) * 100) / 100:.2f} A. "
            f"The limit is {MAX_AMPS} A. The whole strip is dimmed whenever it needs more.\n"
            "To use less, light fewer LEDs or use darker colors."
        )
        problems.append(Problem(file, None, text + _say_which(dimmed, answers), is_warning=True))
    return problems


def _find_fast(flashes):
    """Keep only the sections that flash too fast."""
    return {name: most for name, most in flashes.items() if most > MAX_FLASHES_PER_SECOND}


def _explain_flashing(owner, answers):
    """Say which sections flash too fast. Each answer has the sections for one alliance."""
    names = dict.fromkeys(name for sections in answers for name in sections)
    most = max(max(sections.values()) for sections in answers)
    return (
        f"{owner} flashes too fast in the section{'' if len(names) == 1 else 's'} "
        f"{', '.join(map(repr, names))}.\n"
        f"An LED flashes at least {most} times in one second. "
        f"The limit is {MAX_FLASHES_PER_SECOND} flashes in one second.\n"
        "Make the color change less often. In pulse or rainbow, use more seconds. "
        "In chase, use a lower speed."
    )


def _find_line(text):
    """Return the line that the engine's message names, or None."""
    found = re.search(r" on line (\d+) of ", (text or "").partition("\n")[0])
    return int(found[1]) if found else None


def _explain_stop(stopped, path, owner):
    """Return the line and the message for a file that never ended, or that ended Python."""
    if isinstance(stopped, Stuck):
        text = (
            f"{owner} took too long.\n"
            "Look for a loop that never ends, such as while True, "
            "or a line that waits, such as sleep."
        )
        return stopped.find_line(path), text
    if isinstance(stopped, OutOfMemory):
        text = (
            f"{owner} used too much memory.\n"
            "Look for a list that keeps growing, or for a very big one. "
            "The LED Pi would show the fallback in its place."
        )
        return None, text
    return None, f"{owner} made Python stop.\nLook for a line that does this, such as os._exit."


def _say_which(alliances, all_alliances):
    """Return a line about the alliances that have the problem, or "" if all of them do."""
    if len(alliances) == len(all_alliances):
        return ""
    return f"\nIt happens when the alliance {' or '.join(ALLIANCES[name] for name in alliances)}."
