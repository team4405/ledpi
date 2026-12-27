"""Reads what a command prints as GitHub does, with the commands to GitHub in it.

It finds commands in the same way as GitHub's own program, in ActionCommand.cs and
ActionCommandManager.cs, but it doesn't do them:
https://github.com/actions/runner/tree/main/src
"""

import re

STOP = "stop-commands"
COMMANDS = {
    *["add-mask", "add-matcher", "add-path", "debug", "echo", "endgroup", "error", "group"],
    *["notice", "remove-matcher", "save-state", "set-env", "set-output", "warning", STOP],
}


def read_as_github(text):
    """Return the commands that GitHub would do, what its log shows, and if commands are on.

    Each command is its name, its settings and its text. The ones that turn commands off and
    on aren't in the list.
    """
    found, log = [], []
    word = None  # What turns commands on again, while they are off.
    for line in re.split(r"\r\n|\r|\n", text):
        names = COMMANDS | {word}
        command = _read_new(line, names) or _read_old(line, names)
        if not command or word and command[0] != word:
            log.append(line)
        elif word:
            word = None
        elif command[0] == STOP:
            if command[2].lower() not in {*COMMANDS, "", "pause-logging"}:
                word = command[2].lower()
        else:
            found.append(command)
            log.append(command[2])  # GitHub shows the text of a note in the log too.
    return found, "\n".join(log), word is None


def _read_new(line, names):
    """Read ::name key=value,key=value::text. Only spaces can come before it."""
    match = re.match(r"\s*::(.*?)::(.*)", line)
    line_ends = {"%0D": "\r", "%0A": "\n"}
    return match and _read(match, names, ",", {**line_ends, "%3A": ":", "%2C": ","}, line_ends)


def _read_old(line, names):
    """Read ##[name key=value;key=value]text. It can be anywhere in the line."""
    match = re.search(r"##\[(.*?)\](.*)", line)
    escaped = {"%3B": ";", "%0D": "\r", "%0A": "\n", "%5D": "]"}
    return match and _read(match, names, ";", escaped, escaped)


def _read(match, names, between, in_settings, in_text):
    def unescape(text, escaped):
        for code, character in {**escaped, "%25": "%"}.items():
            text = text.replace(code, character)
        return text

    name, _, settings = match[1].partition(" ")
    if name.lower() not in names:
        return None
    pairs = [pair.split("=", 1) for pair in settings.split(between) if "=" in pair]
    settings = {key: unescape(value, in_settings) for key, value in pairs}
    return name.lower(), settings, unescape(match[2], in_text)
