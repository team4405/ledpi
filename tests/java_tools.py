"""Finds Java and WPILib for the tests.

A laptop without them skips those tests, but a pull request must run them.
"""

import os
import re
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path

WPILIB_FOLDER = Path(__file__).parents[1] / ".wpilib-2027"

# The files that tests/wpilib-2027.txt gets, and the SHA-256 checksum of each one. The server
# has the checksum at the same address, with .sha256 at the end.
WPILIB_CHECKSUMS = {
    "ntcore-java-2027.1-1.0-beta.jar": (
        "852abca93a57d6ea002139434fe0710ee4579035d55d212aa07e59dc99762b41"
    ),
    "wpilibj-java-2027.1-1.0-beta.jar": (
        "48f18d22f1cd87a0b884b651a026fce8e0b4eccd8dbe6238944d625acb10cb93"
    ),
    "wpimath-java-2027.1-1.0-beta.jar": (
        "7f57117bde2dc3399213aa4566253dac597ba521aed6857c4440f4447037c337"
    ),
    "wpiutil-java-2027.1-1.0-beta.jar": (
        "8450b222077272c5c19efc5e0966dbb60c75d92471825b7e632d7586b86f48fd"
    ),
}


def skip(test, message):
    """Skip a test on a laptop, because something isn't set up. On GitHub, it fails."""
    message += " README.md says how to set it up, under 'Run the tests'."
    if os.environ.get("CI"):  # GitHub sets this.
        test.fail(message)
    test.skipTest(message)


def find_java(test, oldest):
    """Return the folder of a Java that can compile, or skip the test."""
    home = os.environ.get("JAVA_HOME")
    found = shutil.which("javac", path=Path(home) / "bin" if home else None)
    if found:
        done = subprocess.run([found, "-version"], capture_output=True, text=True, timeout=30)
        version = re.search(r"javac (\d+)", done.stdout + done.stderr)
        if version and int(version[1]) >= oldest:
            return Path(found).parent
    skip(test, f"This test needs Java {oldest} or newer.")


def compile_java(test, java, files, folder, *options):
    """Compile Java files into a folder. The test fails if Java finds a mistake."""
    done = subprocess.run(
        [java / "javac", "-encoding", "utf-8", "-d", folder, *options, *files],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    test.assertEqual(done.returncode, 0, f"The Java files don't compile.\n{done.stdout}")


def find_wpilib(test):
    """Return the WPILib files, or skip the test. It fails if one isn't the file we expect."""
    files = [WPILIB_FOLDER / name for name in WPILIB_CHECKSUMS]
    if not all(file.exists() for file in files):
        skip(test, "This test needs the WPILib 2027 files.")
    for file in files:
        checksum = sha256(file.read_bytes()).hexdigest()
        test.assertEqual(checksum, WPILIB_CHECKSUMS[file.name], f"{file.name} is a wrong file.")
    return files
