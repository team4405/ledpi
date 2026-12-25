"""The Java file with the mode list, for the robot code. make_java.py writes it."""

from led_pi.mode_list import find_version
from season_check.problem import Problem

JAVA_FILE = "java/leds/LedMode.java"  # Where it is in the repo.

TEXT = """\
// make_java.py made this file from season/modes.py. Don't change it by hand.
// After the mode list changes, make it again and copy it into the robot code.
package leds;

/** Every mode in the mode list, in alphabetical order. */
public enum LedMode {{
  {modes};

  /** The version of the mode list. The LED Pi records a warning if its own is different. */
  public static String version() {{
    return "{version}";
  }}
}}
"""


def make_java(modes):
    """Return the text of the Java file. The names must already be right for Java."""
    return TEXT.format(modes=",\n  ".join(sorted(modes)), version=find_version(modes))


def check_java_file(folder, modes):
    """Return a list with a Problem if the Java file doesn't match the mode list."""
    path = folder.parent / JAVA_FILE
    # This reads Windows line endings as normal ones, because Git can change them.
    text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else None
    if text == make_java(modes):
        return []
    text = (
        f"This file doesn't match the mode list in {folder.name}/modes.py.\n"
        "To make it again, run this command: python3 make_java.py (on Windows: py make_java.py).\n"
        "Then copy the file into the robot code."
    )
    return [Problem(JAVA_FILE, None, text)]
