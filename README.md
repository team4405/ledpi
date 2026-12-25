# LED Pi

The LEDs on Team 4405's robot. The robot code picks a mode, and students write a pattern that decides how that mode looks.

You can change a pattern in a web page and see it on a drawing of the strip. The page runs the same Python files that the tests check.

## Open the simulator

You need Python 3.9 or newer, and a copy of this repo. You don't need internet.

1. Open a terminal in the repo's folder.
2. Type one command.

   | Your computer | Command |
   | --- | --- |
   | Windows | `py simulate.py` |
   | Mac | `python3 simulate.py` |

3. The simulator opens in your browser. If it doesn't, copy the address from the terminal into your browser.
4. Pick a mode and an alliance. Change the pattern and watch the strip.

Keep the terminal open while you work. To stop the simulator, press Ctrl+C in the terminal.

If the command can't start, it says what to do. Opening `index.html` by double-clicking it doesn't work.

### Use VS Code

1. Open the simulator with the command above.
2. In VS Code, open a file in `season/patterns/`, change it and save it.
3. The strip changes in about a second. In the simulator, pick the mode that belongs to the file.

After you save the mode list, the layout or anything in `engine/`, reload the page.

### Keep your work and hand it in

Your changes in the simulator are a **draft**. It stays in this browser, on this computer, after you close the page. A private window doesn't keep drafts, and clearing your browsing data deletes them.

While a pattern has a draft, the strip shows the draft. Saving that file in VS Code doesn't change the strip, but a message tells you that the file has changed. To see the file, click **Go back to the repo's version**. This deletes the draft, so the simulator asks you first.

To hand in a pattern, you need internet and a GitHub account:

1. In the simulator, copy your whole pattern.
2. Click the link under it, such as **Open aiming.py on GitHub**. Then click the pencil button.
3. Replace everything in the file on GitHub with your pattern.
4. Click **Commit changes** and follow the steps to propose your change.

**Download** gives you the pattern as a file, such as `aiming.py`. In a copy of the repo, put it in `season/patterns/` in place of the old one. If your browser named it `aiming (1).py`, change the name back to `aiming.py` first.

## Write a pattern

Each mode has one pattern, in `season/patterns/`. A pattern is a function named `draw`. It runs many times each second and gives every section its color for that moment.

```python
def draw(strip, alliance, time):
    strip.fill(alliance.color)
    strip["ring"].pulse((0, 255, 0), time)
```

- `strip` is the whole strip. `strip["ring"]` is one section. The section names are in `season/layout.py`.
- `alliance.color` is red or blue, or a dim white when the alliance isn't known yet. `alliance.name` is `"red"`, `"blue"` or `None`.
- `time` is in seconds, and it always counts up. Use it to make things move.

The helpers work on the whole strip and on one section:

| Helper | What it does |
| --- | --- |
| `fill(color)` | Gives every LED the same color |
| `chase(color, time, speed=8, length=4, gap=4)` | Moves groups of lit LEDs along. `speed` is in LEDs per second |
| `pulse(color, time, seconds=2)` | Fades the color down and back up. `seconds` is how long that takes |
| `rainbow(time, seconds=10, brightness=1)` | Moves a rainbow along. `seconds` is how long one trip takes. `brightness` is from 0 to 1, and a smaller number is darker |

A color is three numbers from 0 to 255, for red, green and blue.

### The limits

Three limits keep people and hardware safe. The engine applies the first two after your pattern has drawn, so you don't have to do anything.

- **Brightness:** no LED goes over 50%. The strip gets half of every number in a color, so 255 becomes 127. The simulator draws the colors brighter than that, so they are easy to see.
- **Current:** the strip's estimated current never goes over 2 A. A frame that needs more is dimmed as a whole, so its colors stay in proportion.
- **Flashing:** no LED may flash more than 5 times in one second. Nothing slows a pattern down for you, so [check your season](#check-your-season) to find one that flashes too fast.

One **flash** is two clear changes, such as on and off again, or red to blue and back. Two kinds of change are clear:

- The LED's red, green, blue or brightness turns back by at least 10% of the brightest an LED may be. It went up and now goes down, or the other way.
- The red, green or blue jumps by at least 25% of that, from one moment to the next.

A slow fade, a rainbow or a slow chase flashes only a few times each second at most, so it isn't a problem. `season_check/flashing.py` has the details.

The simulator shows the estimate, and tells you when the current limit dims your pattern. To use less current, light fewer LEDs, use darker colors, or give `rainbow` a lower `brightness`. The estimate counts about 20 mA for each color at full brightness in an LED, plus about 1 mA for every LED, even a dark one.

All three limits are in `engine/limits.py`. Only a mentor changes them. A pattern that sets those numbers changes nothing. Python can't stop a pattern that is written to change the engine's own code, so someone still has to read each pattern before it goes on the robot.

### If your pattern has a mistake

The strip shows the plain alliance color, and the other modes still work. The simulator shows a message that names the pattern and the line. Fix that line, and your pattern comes back.

A pattern that never ends, or that makes Python stop, takes longer to notice. Then the message names only the pattern.

A pattern that crashed is tried again the next time the mode changes, in the simulator and on the robot.

### What shows without a pattern

These are built in, so you don't write them. Pick one under **Show** in the simulator to see it.

| When | What shows |
| --- | --- |
| The robot is disconnected, or hasn't sent a mode yet | A slow white pulse. Don't use this look for a mode |
| The robot sends a mode that isn't in `season/modes.py` | Purple and yellow blocks |
| Someone runs the section test, to check the strip | Each section in its own color |

## Check your season

One command says if the season is safe to use. Run it before you hand in a change. You need Python 3.10 or newer, and you don't need internet.

| Your computer | Command |
| --- | --- |
| Windows | `py check.py` |
| Mac | `python3 check.py` |

It draws every pattern for both alliances, and for when the alliance isn't known yet. It takes a few seconds, and it lists everything it finds:

- **A problem** has to be fixed. A mode has no pattern, a pattern has no mode, a mode's name is repeated or doesn't work in Java, or a pattern crashes, never ends or flashes too fast.
- **A warning** is something to know. The current limit dims the pattern, so it looks darker on the robot.

Each one names the file, the line if there is one, and what to do. The same command runs on every pull request, and the log of that check lists every problem.

It draws the first 30 seconds of each pattern, and 5 more seconds from an hour later. It can't find:

- a problem that shows only at another time;
- fast flashing in a pattern that reads the computer's own clock. Use `time` instead;
- very dim blinking, because a change under 10% of the brightest an LED may be doesn't count as a flash.

## Run the tests

You need Python 3.11 or newer. Set up once. This makes a private folder for the test tools, so nothing else on your computer changes except a browser that the tests use.

On Mac or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
```

On Windows, in Command Prompt:

```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
```

Then run every test with one command:

```sh
python -m unittest
```

In a new terminal, run the `activate` line again first. The same tests run on every pull request.

## Find your way around

| Folder | What is in it |
| --- | --- |
| `season/` | The mode list, the layout and the patterns. This is the part students edit |
| `engine/` | The shared code that turns a mode into LED colors, and the limits |
| `simulator/` | The web page |
| `simulate.py` | The command that opens the simulator |
| `check.py` | The command that checks the season |
| `season_check/` | How the check works |
| `tests/` | The tests |
| `docs/` | Why we made our main choices |

When you make a season repo from this one, put its name in `simulator/repo.js`, so the GitHub link opens the right page.

[CONTEXT.md](CONTEXT.md) explains the words we use.

## License

[MIT](LICENSE). The Python runtime in `simulator/vendor/pyodide/` has [its own licenses](simulator/vendor/pyodide/README.md#licenses).
