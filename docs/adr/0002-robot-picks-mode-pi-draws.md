# The robot code picks the mode, and the LED Pi draws it

The robot code sends one mode, the alliance and the mode list's version. The LED Pi decides only how that looks. We chose this over sending facts, such as "aiming" and "enabled", and letting the Pi work out which matters most. The robot code already knows what the robot is doing, and keeping the choice in one place stops two parts of the code from fighting over the LEDs.

## Consequences

- Students can redesign any pattern without changing the robot code. Adding a mode, or changing which mode wins, needs a robot code change.
- The simulator can't show which mode wins, because that choice is in the robot code.
- The names must match on both sides. This repo owns the mode list and makes the Java file from it, so a misspelled mode won't compile. The robot sends the list's version, so an old copy is noticed.
- The LED Pi handles "no connection" itself, because a disconnected robot can't ask for it.
