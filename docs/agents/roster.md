# Agent roster

The agents this repo routes issues to. Trimmed by hand to the ones that fit this
repo. Re-running `triage --setup` replaces this file with every installed agent
and drops `general-purpose`, so trim it again afterward.

## general-purpose

Use when the issue is mostly Python (the engine, patterns, limits, checks, the LED Pi
program and the deploy command), the Java files for the robot code, or the guides.
Built into Claude Code, so `triage --setup` does not find it.

## web-agents:frontend-developer

Use when the issue is mostly about the simulator web page: its layout, controls,
drawing of the strip, editor, saved drafts, download and offline use. Not for issues
that are mostly engine or pattern code, even if they add a control to the page.

## agents:shell-developer

Use when the issue is a shell script that runs on the LED Pi, such as the one that sets
up a fresh SD card. Not for the deploy command, which is Python so that it also works
from Windows laptops.
