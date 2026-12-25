# Try a new version before the LED Pi keeps it

A deploy can bring a version that doesn't start. The connection can drop, and the LED Pi can restart at any moment. In all of these cases, the LED Pi must end up with a version that starts, without help from a laptop.

So the link `current` always points to the last good version, and it changes only after the new version has run:

1. The new version is a complete folder in `releases/`, as in [ADR 0005](0005-only-root-writes-the-led-pis-code.md).
2. The LED Pi starts it with a service file in `/run`, which systemd uses in place of the one in `/etc`.
3. The program tells systemd when the strip shows the first frame that the patterns' own Python has drawn. The deploy waits up to 50 seconds for that, because the program itself gives that Python 30 seconds to start. Then it waits 5 more seconds and checks that the program hasn't stopped.
4. If all is well, `current` changes, and then the file in `/run` is removed. If not, only the file in `/run` is removed, and the last good version starts.

The service in `/etc` is a link too. It goes through `current`, to the service file of the version that runs. So changing `current` changes the code, its packages and its service in one step.

A restart empties `/run`. So if the LED Pi restarts before step 4, it starts the last good version. `led_pi/switch.sh` does steps 2 to 4 as a service of its own, so it doesn't need the connection.

## Considered options

- **Change `current` first, and change it back after a failure:** simpler, but after a restart in the middle, the LED Pi would start a version that nobody has tried. Something else would have to notice that.
- **Copy the service file to `/etc`:** then a restart between two steps could leave new code with an old service file, and nothing might start.
- **Wait a fixed time and see if the program still runs:** this can't tell a program that works from one that never shows a frame.
- **Copy the code over one connection and start it over another:** the usual way, but then ssh can ask for the password twice. The deploy uses one connection. The LED Pi gets the code through a port that ssh passes on to the laptop, because sudo needs the terminal for its own question.

## Consequences

- The setup script uses the same steps when it runs again. The first setup has no older version, so it doesn't try the new one first. It does the same if the LED Pi has to restart before the program can run.
- An LED Pi from an older setup script still has a file in `/etc`, not a link. The next deploy or setup makes it a link first, while the version that belongs to that file still runs.
- Another link in `/etc` makes systemd start the program with the system. Each deploy and each setup checks both links and makes a missing one again. So after "The new version runs.", the program also starts after a restart.
- `systemctl disable ledpi` removes both links, and the next deploy brings them back. To stop the LEDs until the next restart, use `systemctl stop ledpi`.
- The LED Pi and the laptop both give the code Unix line endings, with `led_pi/unix_lines.py`. So the same commit has the same ID, no matter how it gets there.
- The LED Pi keeps the 5 newest versions and the last good one.
