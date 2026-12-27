"""Explains a mistake in a student's file, in words a new student can follow."""

import ast
import inspect
import linecache
import math
import re
from dataclasses import FrozenInstanceError
from pathlib import Path
from traceback import walk_tb

from engine.mistakes import Mistake, did_you_mean
from engine.strip import Leds, Strip

HELPERS = [name for name in vars(Leds) if not name.startswith("_")]

# Python's own functions that a pattern is likely to use.
FUNCTIONS = ["abs", "float", "int", "len", "max", "min", "print", "range", "round", "sum"]

# Part of Python's message for code it can't read, and what to tell the student.
UNREADABLE = [
    ("was never closed", "A bracket on this line is never closed."),
    ("unmatched", "This line has a closing bracket that has no partner."),
    ("does not match opening", "The brackets don't match, on this line or one above it."),
    ("expected ':'", "This line needs a colon (:) at its end."),
    ("forgot a comma", "A comma may be missing on this line."),
    ("unterminated", "Some text on this line has no closing quote mark."),
    (
        "invalid character",
        "This line has a character that Python can't read, such as a curly quote. "
        "Type it again here.",
    ),
    ("'=='", "Use == to compare two values. One = gives a name its value."),
    (
        "expected an indented block",
        "The lines inside a def, an if or a for need four more spaces than the line above them.",
    ),
    ("unexpected indent", "This line has too many spaces at its start."),
    ("unindent does not match", "The spaces at the start don't line up with the lines above it."),
    ("tabs and spaces", "The start of this line mixes tabs and spaces. Use only spaces."),
    (
        "",
        "Python can't read this line. Look for a wrong word, or a missing bracket, comma or quote.",
    ),
]

# The same for a value of the wrong kind.
WRONG_KINDS = [
    ("'method' object is not subscriptable", "Use round brackets here, not square ones."),
    ("'float' object cannot be", "This needs a whole number. Use int(...) to make one."),
    (
        "can't multiply sequence",
        "You can't multiply a group of numbers, such as a color. Multiply its numbers one at a time.",
    ),
    ("", "This line has a kind of value that doesn't work there."),
]


def explain(error, path, owner, drawing=False):
    """Say where the mistake is, show the line, and say what is wrong.

    path: the file with the mistake.
    owner: what the file holds, such as "The AIMING pattern".
    drawing: True for a pattern, so that advice about drawing makes sense.
    """
    frame, line = _find_place(error, path)
    place = f"on line {line} of {path.name}" if line else f"in {path.name}"
    message = [f"{owner} has a mistake {place}."]

    linecache.checkcache(str(path))
    code = linecache.getline(str(path), line).strip() if line else ""
    if code:
        message.append(f"    {code}")

    try:
        message += _describe(error, frame, line, drawing)
    except (Exception, SystemExit):  # Some errors can't even be printed.
        message.append(f"Python says: {type(error).__name__}")
    return "\n".join(message)


def _describe(error, frame, line, drawing):
    """Return plain words, if we have some, and then Python's own message."""
    if isinstance(error, Mistake):
        return [str(error)]
    words = _find_words(error, frame, line, drawing)
    return [*([words] if words else []), _quote_python(error)]


def _find_place(error, path):
    """Return what was running in this file, and its line. Each is None if there isn't one."""
    if isinstance(error, SyntaxError) and error.filename == str(path):
        return None, error.lineno
    places = [
        (frame, line)
        for frame, line in walk_tb(error.__traceback__)
        if frame.f_code.co_filename == str(path)
    ]
    if places:
        return places[-1]
    return None, getattr(error, "line", None)


def _quote_python(error):
    """Return Python's own message, so a student can learn it or search for it."""
    # The full text of these two has the file's whole path in it.
    text = getattr(error, "msg", None) or getattr(error, "strerror", None) or str(error)
    return f"Python says: {type(error).__name__}: {text}".removesuffix(": ")


def _find_words(error, frame, line, drawing):
    """Say what is wrong in plain words, or return None for a mistake we don't know."""
    match error:
        case SyntaxError(text=str(text)) if text.strip().startswith("else if"):
            return "Python spells this elif, not else if."
        case SyntaxError():
            return next(words for part, words in UNREADABLE if part in str(error.msg))
        case UnboundLocalError():
            words = "This line uses a name that has no value yet in this function."
            return f"{words} To make things move, use time." if drawing else words
        case NameError(name=str(name)) if frame:
            return _explain_name(name, frame, line, drawing)
        case FrozenInstanceError():
            return "You can't change the alliance. Use your own name, such as COLOR = (0, 255, 0)."
        case AttributeError(name=str(name)):
            return _explain_attribute(name, error.obj, drawing)
        case TypeError():
            return _explain_type(str(error))
        case ZeroDivisionError():
            return "This line divides by zero."
        case IndexError():
            return "This line asks for an item past the end of a list."
        case KeyError(args=[key]):
            return f"This dictionary has nothing stored under {key!r}."
        case ModuleNotFoundError():
            return f"Python can't find {error.name!r}. You can use only what the simulator's Python has."
        case FileNotFoundError(filename=str(name)):
            return f"Python can't find the file {Path(name).name}."
        case RecursionError():
            return "A function keeps calling itself and never finishes."
        case SystemExit():
            return "This file can't stop Python. Take this line out."


def _explain_name(name, frame, line, drawing):
    known = {**frame.f_globals, **frame.f_locals}
    unknown = f"Python doesn't know the name {name!r}."
    if name in ("math", "random"):
        return f"Add this line at the top: import {name}"
    if not drawing:
        return f"{unknown} If it is text, put quotes around it."

    strips = [value for value in known.values() if isinstance(value, Strip)]
    if any(name in strip.section_names for strip in strips):
        return f'A section\'s name needs quotes, such as strip["{name}"].'
    if name in ("strip", "alliance", "time") and frame.f_code.co_name != "draw":
        return f"Only draw knows {name!r}. Lines inside draw need four spaces at their start."
    if name in HELPERS:
        return f"{name} needs something to draw on, such as strip.{name}(...)."
    if _is_called(name, frame, line):
        guess = _suggest_function(name, known)
    else:
        guess = did_you_mean(name, [*known, "True", "False", "None"])
    if guess:
        return unknown + guess
    if hasattr(math, name):
        return f"Add this line at the top: from math import {name}"
    return (
        f"{unknown} Check the spelling. "
        f"If it is a color, add it at the top, such as {name} = (255, 0, 0)."
    )


def _suggest_function(name, known):
    """Return a hint for a name that is called, or "" if none is close.

    Other names don't get this one, because orange is close to range.
    """
    own = [choice for choice, value in known.items() if callable(value)]
    choices = [*own, *FUNCTIONS, *HELPERS]
    swapped = [choice for choice in choices if sorted(choice) == sorted(name)]
    return (
        did_you_mean(name, swapped, closeness=0)  # The same letters in another order.
        or did_you_mean(name, choices, closeness=0.85)  # Not lower: paint is close to print.
        or did_you_mean(name, own)
    )


def _is_called(name, frame, line):
    """Return True if this line calls the name like a function, such as rang(3)."""
    try:
        code = ast.parse("".join(linecache.getlines(frame.f_code.co_filename)))
    except (SyntaxError, ValueError):
        return False  # Someone changed the file while the code from before still runs.
    return any(
        isinstance(part, ast.Call)
        and isinstance(part.func, ast.Name)
        and (part.func.id, part.func.lineno) == (name, line)
        for part in ast.walk(code)
    )


def _explain_attribute(name, thing, drawing):
    if isinstance(thing, Strip) and name in thing.section_names:
        return f'A section needs brackets and quotes: strip["{name}"]'
    if isinstance(thing, Leds):
        return (
            f"There is no {name!r} here.{did_you_mean(name, HELPERS)} "
            f"You can use {', '.join(HELPERS)}."
        )
    if thing is None:
        words = f"This is None, so it has no {name!r}."
        return f"{words} alliance.name is None until the alliance is known." if drawing else words
    if name == "sleep":
        return "A pattern can't wait. It runs many times each second. Use time to make things move."
    choices = [choice for choice in dir(thing) if not choice.startswith("_")]
    return f"There is no {name!r} here.{did_you_mean(name, choices)}"


def _explain_type(text):
    """Python's message is the only place that says which kind of TypeError this is."""
    if found := re.search(r"(\w+)\(\) missing .*: (.*)", text):
        return f"{found[1]} is missing a value: {found[2]}."
    if found := re.search(r"(\w+)\(\) got an unexpected keyword argument '(\w+)'", text):
        helper, name = found.groups()
        choices = inspect.signature(getattr(Leds, helper)).parameters if helper in HELPERS else []
        return f"{helper} doesn't use {name!r}.{did_you_mean(name, choices)}"
    if found := re.search(r"(\w+)\(\) takes .* given", text):
        words = f"{found[1]} has too many values."
        if found[1] in HELPERS:
            words += " A color needs its own brackets, such as fill((0, 255, 0))."
        return words
    for part, words in WRONG_KINDS:
        if part in text:
            return words
