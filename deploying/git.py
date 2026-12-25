"""Asks Git which commit this copy of the repo has. It never changes anything."""

import os
import shutil
import subprocess
from hashlib import sha1

from led_pi.unix_lines import use_unix_lines

MAIN = "origin/main"  # What this laptop downloaded last from main on GitHub.


class NoCommit(Exception):
    """Nobody can say which commit this is. The message says why."""


def look_up_commit(repo):
    """Return the Commit that this copy of the repo has."""
    program = shutil.which("git")
    if not program:
        raise NoCommit("This laptop has no git command. GitHub Desktop doesn't add one.")

    def git(*arguments):
        done = subprocess.run(
            [program, "-c", "log.showSignature=false", "-c", "i18n.logOutputEncoding=UTF-8", *arguments],
            cwd=repo,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
        )
        return done.returncode, done.stdout, done.stderr.decode("utf-8", "replace")

    code, folder, problem = git("rev-parse", "--show-prefix")
    if code and "not a git repository" not in problem:
        raise NoCommit(f"Git doesn't work here. It says: {problem.strip()}")
    if code or folder.strip():  # Or this copy is in a folder of another repo.
        raise NoCommit("This copy of the repo is a download, and Git doesn't know it.")
    code, line, _ = git("log", "-1", "--no-color", "--format=%H %cs %s")
    if code:
        raise NoCommit("This repo has no commit yet.")
    return Commit(git, line.decode("utf-8", "replace").strip("\n"))


def _hash(data):
    """Return the name that Git gives to a file with these bytes."""
    return sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Commit:
    def __init__(self, git, line):
        self._git = git
        self.line = line  # The commit, its date and its title, as in led_pi/version.txt.

    def _read(self, *arguments):
        code, data, problem = self._git(*arguments)
        if code:
            raise NoCommit(f"Git can't read this copy of the repo. It says: {problem.strip()}")
        return data

    def _list(self, *arguments):
        text = self._read(*arguments).decode("utf-8", "replace")
        return [name for name in text.split("\0") if name]

    def list_files(self, names):
        """List the files as they are now, without the ones that Git ignores."""
        return self._list(
            "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *names
        )

    def list_changes(self, files, names):
        """List each file that isn't the same as in the commit. Line endings don't count.

        files: the bytes that the deploy sends, with Unix line endings.
        """
        committed = {}  # The name that Git gives to the bytes of each file.
        for line in self._list("ls-tree", "-r", "-z", "HEAD", "--", *names):
            about, name = line.split("\t", 1)
            committed[name] = about.split()[2]
        now = {name: _hash(data) for name, data in files.items() if name.split("/")[0] in names}

        def is_different(name):
            if name not in committed or name not in now:
                return True
            # Someone can also commit a file with Windows line endings.
            return committed[name] != now[name] and files[name] != use_unix_lines(
                self._read("cat-file", "blob", committed[name])
            )

        return sorted(filter(is_different, {*committed, *now}))

    def explain_if_not_merged(self):
        """Return a warning, or None if the commit is in main on GitHub."""
        if self._git("rev-parse", "--verify", "--quiet", f"{MAIN}^{{commit}}")[0]:
            return (
                "This copy of the repo doesn't know main on GitHub, so it can't tell if this "
                "commit is merged."
            )
        if self._git("merge-base", "--is-ancestor", "HEAD", MAIN)[0]:
            return (
                "This commit isn't merged into main, as far as this laptop knows. "
                "It only knows what it last downloaded from GitHub."
            )
        return None
