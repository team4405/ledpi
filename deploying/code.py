"""Collects the code that a deploy sends, and what the check needs.

The same commit always gives the same files, on every laptop. So the version on the LED Pi
has the same ID.
"""

import io
import os
import tarfile
from pathlib import Path

from deploying.git import NoCommit, look_up_commit
from led_pi.unix_lines import use_unix_lines
from led_pi.version import CHANGED, UNSURE, VERSION_FILE, is_marked

# What the LED Pi runs. set_up_led_pi.sh has this list too, and a test compares them.
CODE = ["engine", "led_pi", "season", "run_leds.py", "requirements-led-pi.txt"]
SENT = [*CODE, "set_up_led_pi.sh"]
FOR_THE_CHECK = ["check.py", "season_check", "java"]

# What Windows or Python leaves in a folder. A name that starts with a dot is left out too.
LEFTOVERS = {"__pycache__", "Thumbs.db", "desktop.ini"}


class CantSend(Exception):
    """This copy of the repo can't be sent. The message says what to do."""


class Code:
    """One version of the code. It stays the same if someone saves a file after this."""

    def __init__(self, repo):
        self.warnings = []
        repo = Path(repo)
        names = [*SENT, *FOR_THE_CHECK]
        try:
            commit = look_up_commit(repo)
            self._files = _read(repo, commit.list_files(names))
            changed = commit.list_changes(self._files, SENT)
        except NoCommit as problem:
            self._files = _read(repo, _list_files(repo, names))
            self.warnings.append(
                f"{problem}\nSo this deploy can't tell if the code is committed, or if it is in main."
            )
            if is_marked(repo):  # GitHub wrote the commit in the download.
                self._mark(self._files[VERSION_FILE], UNSURE)
            else:
                self._mark(b"unknown\n", None)
            return
        if changed:
            self.warnings.append(
                "This code has changes that aren't committed:\n"
                + "\n".join(f"    {name}" for name in changed)
            )
        if not_merged := commit.explain_if_not_merged():
            self.warnings.append(not_merged)
        self._mark(commit.line.encode() + b"\n", CHANGED if changed else None)

    def _mark(self, line, note):
        """Write the version in the file that the LED Pi reads. See led_pi/version.py."""
        self._files[VERSION_FILE] = line.splitlines()[0] + b"\n" + (f"{note}\n".encode() if note else b"")

    def write_to(self, folder):
        """Write everything in a folder, for the check."""
        for name, data in self._files.items():
            path = Path(folder) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def pack(self):
        """Return what the LED Pi gets, as the bytes of a .tar.gz file."""
        packed = io.BytesIO()
        with tarfile.open(fileobj=packed, mode="w:gz") as archive:
            for name, data in sorted(self._files.items()):
                if name.split("/")[0] in SENT:
                    entry = tarfile.TarInfo(name)  # An ordinary file that nobody has to run.
                    entry.size = len(data)
                    archive.addfile(entry, io.BytesIO(data))
        return packed.getvalue()


def _list_files(repo, names):
    """List every file, for a copy of the repo without Git."""
    for name in names:
        if (repo / name).is_file():
            yield name
        for folder, folders, files in os.walk(repo / name):
            folders[:] = [each for each in folders if not _is_leftover(each)]
            for file in files:
                if not _is_leftover(file):
                    yield (Path(folder) / file).relative_to(repo).as_posix()
            for each in folders:  # os.walk doesn't go into a link, so _read has to see it.
                if (Path(folder) / each).is_symlink():
                    yield (Path(folder) / each).relative_to(repo).as_posix()


def _is_leftover(name):
    return name.startswith(".") or name in LEFTOVERS


def _read(repo, names):
    files = {}
    for name in names:
        path = repo / name
        if path.is_symlink():
            raise CantSend(f"{name} is a link. Replace it with an ordinary file.")
        if path.is_file():  # Git also lists a file that someone has deleted.
            files[name] = use_unix_lines(path.read_bytes())
    for name in SENT:
        if not any(file == name or file.startswith(f"{name}/") for file in files):
            raise CantSend(f"There is no {name} here. Get the whole repo again.")
    return files
