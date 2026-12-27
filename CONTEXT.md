# LED Pi

The LEDs on Team 4405's robot: what the robot code asks for, what the students draw, and what keeps the LEDs safe. This repo is the starter that each season's repo is made from.

## Language

### What the LEDs show

**Mode**:
One named thing the robot is doing or needs to tell people, such as `AIMING`. The robot code picks exactly one at a time.
_Avoid_: State, status, LED command

**Pattern**:
The student-written drawing for one mode. It decides the color of every section at each moment.
_Avoid_: Animation, effect, program

**Built-in pattern**:
A pattern the LED Pi shows without the robot asking, such as "no connection". Students don't write these.
_Avoid_: Default mode, system mode

**Fallback**:
The plain alliance color shown in place of a pattern that crashed.
_Avoid_: Default pattern, error pattern

**Mode list**:
The one list of every mode in a season. The robot code's copy is made from it.
_Avoid_: Enum, state table

**Mode list version**:
A short code made from the names in a mode list. The robot sends the version of its copy, so the LED Pi notices when the two lists are different.
_Avoid_: Release, season version

### The strip

**Section**:
A named run of LEDs that patterns can draw on, such as the ring or the left side.
_Avoid_: Segment, zone, range

**Layout**:
The list of a robot's sections, in wiring order, with each one's length and place on the robot.
_Avoid_: Strip config, LED map

**Section test**:
A built-in pattern that shows each section in its own color, to check the layout against the real wiring.
_Avoid_: Test mode, demo

### Who does what

**LED Pi**:
The Raspberry Pi that only runs the LEDs. It is separate from the computers that run vision.
_Avoid_: Coprocessor, the Pi (when a vision computer could be meant)

**Engine**:
The shared code that turns a mode into LED colors, and keeps every frame inside the brightness and current limits. Students don't edit it.
_Avoid_: Framework, library, backend

**Limits**:
The most brightness, current and flashing that we allow. The engine keeps every frame inside the brightness and current limits. The check finds a pattern that breaks the flashing limit.
_Avoid_: Settings, safety mode

**Check**:
The command that says whether a season is safe to use. It draws every pattern and lists every problem it finds, on a laptop, on each pull request and before each deploy.
_Avoid_: Test, linter, validation

**Simulator**:
The web page that runs the real patterns on a drawing of the strip.
_Avoid_: Emulator, preview, playground

**Pretend robot**:
A command that sends modes from a laptop, as the robot code does.
_Avoid_: Fake robot, mock, robot simulator

**Pretend strip**:
A drawing of the strip in the terminal, in place of the real one. It shows what the LED Pi program sends to the strip.
_Avoid_: Simulator (that is the web page), emulator

**Draft**:
A student's own version of a pattern, kept in their browser until the repo has the same text or they delete it.
_Avoid_: Autosave, local copy, unsaved changes

### Seasons and changes

**Season**:
One year's modes, layout, patterns and settings, for one robot and one game.
_Avoid_: Project, config, theme

**Starter**:
The `ledpi` repo, with a sample season that isn't tied to any game.
_Avoid_: Base, upstream, parent repo

**Season repo**:
A new repo made from the starter for one year, such as `ledpi-2027`.
_Avoid_: Fork, branch

**Deploy**:
Copying one version of the code from a laptop to the LED Pi and starting it.
_Avoid_: Upload, flash, push

**Last good version**:
The version of the code that ran on the LED Pi before a deploy. It runs again if the new one doesn't start.
_Avoid_: Backup, rollback

**Bench test**:
Running the real LED Pi and strip on a table, with a laptop acting as the robot.
_Avoid_: Simulation, robot test
