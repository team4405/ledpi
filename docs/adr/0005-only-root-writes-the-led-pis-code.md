# Let only root write the code on the LED Pi

The package for the strip needs root to start. So the LED Pi program starts as root, reads the season's mode list, layout and settings, starts the strip, and only then becomes an ordinary user. Anyone who can change the settings, the program or its packages could run anything as root the next time it starts.

So root owns all of it, in `/opt/ledpi`, and nobody else can write there. The program becomes `ledpi-program`, a user who can't log in and owns nothing. `set_up_led_pi.sh` makes that folder:

| Path | What it is |
| --- | --- |
| `packages/ID/` | The Python packages. The ID is the first 12 characters of the SHA-256 checksum of `requirements-led-pi.txt` |
| `releases/ID/` | One version of the code. Its link `.venv` points to its packages |
| `current` | A link to the version that runs |

A folder gets its name only when it is complete. Changing the one link `current` changes the code and its packages together.

## Considered options

- **Keep the code in a person's home folder:** simpler, and a deploy could copy straight into it. But then that login, and every program it runs, could become root without a password.
- **Run everything as root:** rejected, because patterns are student code, and they would have all rights on the LED Pi.

## Consequences

- A deploy can't copy straight into `/opt/ledpi`. It has to send the new version to a folder that a login owns. Then one small step with `sudo` puts it in `releases/` and changes `current`.
- That step first makes root's own copy, in a folder that only root can read, and checks the copy. After that it reads only the copy. The person could change their files after a check, or make one a link. Root would follow a link to any file, and then everybody could read it. For the same reason, it reads the person's files with their rights, and it stops if the copy has a link.
- The settings run as code while the program is still root, so only the software mentor approves them. The mode list and the layout are only read, never run. So neither of them can run a pattern as root, and a student lead can approve the layout.
- To go back to the last good version, start its folder again. [ADR 0006](0006-try-a-new-version-before-keeping-it.md) says how a deploy does that.
- A new version with other packages needs the setup script and internet once. If its `packages/ID/` is already there, it needs neither.
