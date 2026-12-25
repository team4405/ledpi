"""Runs Git in the tests. It never uses the repo or the settings of the person who runs them."""

import os
import shutil
import subprocess

from tests.java_tools import skip


def git_settings(environment=os.environ, settings_file=os.devnull):
    """Return this environment, with only this file of settings for Git."""
    people = {
        f"GIT_{role}_{part}": "sam@example.com"
        for role in ["AUTHOR", "COMMITTER"]
        for part in ["NAME", "EMAIL"]
    }
    dates = {f"GIT_{role}_DATE": "2026-02-03T12:00:00+0000" for role in ["AUTHOR", "COMMITTER"]}
    # While Git runs a hook, it sets GIT_DIR and others. They would send every command here to
    # the repo of the person who runs the tests.
    others = {name: value for name, value in environment.items() if not name.startswith("GIT_")}
    return {
        **others,
        "GIT_CONFIG_GLOBAL": str(settings_file),
        "GIT_CONFIG_NOSYSTEM": "1",
        **people,
        **dates,
    }


def run_git(folder, *arguments, settings_file=os.devnull):
    """Run one Git command in a folder, and return what it says. A failure stops the test."""
    done = subprocess.run(
        ["git", *arguments],
        cwd=folder,
        env=git_settings(settings_file=settings_file),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        timeout=30,
    )
    if done.returncode:
        raise AssertionError(f"git {' '.join(arguments)}\n{done.stdout}")
    return done.stdout.strip()


def find_git(test):
    """Skip a test on a laptop without Git."""
    if not shutil.which("git"):
        skip(test, "This test needs Git.")
