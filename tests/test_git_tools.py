"""Tests for how the other tests use Git."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.git_tools import find_git, run_git


class GitToolsTest(unittest.TestCase):
    def setUp(self):
        find_git(self)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()

    def make_repo(self, name, title):
        repo = self.folder / name
        repo.mkdir()
        run_git(repo, "init", "--quiet", "--initial-branch=main")
        (repo / "file.txt").write_text(title, encoding="utf-8")
        run_git(repo, "add", "--all")
        run_git(repo, "commit", "--quiet", "--message", title)
        return repo

    def test_git_never_changes_the_repo_that_a_hook_works_on(self):
        # Git sets these while it runs a hook, such as one that runs the tests before a commit.
        persons = self.make_repo("persons", "The person's own commit")
        before = {file: file.read_bytes() for file in persons.rglob("*") if file.is_file()}
        hook = {
            "GIT_DIR": str(persons / ".git"),
            "GIT_WORK_TREE": str(persons),
            "GIT_INDEX_FILE": str(persons / ".git" / "index"),
        }

        with mock.patch.dict(os.environ, hook):
            tests = self.make_repo("tests", "A commit of the tests")

        after = {file: file.read_bytes() for file in persons.rglob("*") if file.is_file()}
        self.assertEqual(sorted(after), sorted(before))
        self.assertEqual([file for file in before if after[file] != before[file]], [])
        self.assertEqual(run_git(tests, "log", "--format=%s"), "A commit of the tests")


if __name__ == "__main__":
    unittest.main()
