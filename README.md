# LED Pi

The LEDs on Team 4405's robot. The robot code picks a mode, and students write a pattern that decides how that mode looks.

You can change a pattern in a web page and see it on a drawing of the strip. The page runs the same Python files that the tests check.

## Open the simulator

You need Python 3.11 or newer, and a copy of this repo.

1. Open a terminal in the repo's folder.
2. Start a small web server on your computer. On Windows, type `py` instead of `python3`.

   ```sh
   python3 -m http.server 8000 --bind 127.0.0.1
   ```

3. Open <http://127.0.0.1:8000/simulator/> in your browser.
4. Pick a mode and an alliance. Change the pattern and watch the strip.

Opening `index.html` by double-clicking it doesn't work. The page needs the web server.

To stop the server, press Ctrl+C in the terminal.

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

Two limits keep people and hardware safe. The engine applies them after your pattern has drawn, so you don't have to do anything.

- **Brightness:** no LED goes over 50%. The strip gets half of every number in a color, so 255 becomes 127. The simulator draws the colors brighter than that, so they are easy to see.
- **Current:** the strip's estimated current never goes over 2 A. A frame that needs more is dimmed as a whole, so its colors stay in proportion.

The simulator shows the estimate, and tells you when the current limit dims your pattern. To use less current, light fewer LEDs, use darker colors, or give `rainbow` a lower `brightness`. The estimate counts about 20 mA for each color at full brightness in an LED, plus about 1 mA for every LED, even a dark one.

Both limits are in `engine/limits.py`. Only a mentor changes them. A pattern that sets those numbers changes nothing. Python can't stop a pattern that is written to change the engine's own code, so someone still has to read each pattern before it goes on the robot.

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

## Run the tests

Set up once. This makes a private folder for the test tools, so nothing else on your computer changes except a browser that the tests use.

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
| `tests/` | The tests |
| `docs/` | Why we made our main choices |

[CONTEXT.md](CONTEXT.md) explains the words we use.

## License

[MIT](LICENSE). The Python runtime in `simulator/vendor/pyodide/` has [its own licenses](simulator/vendor/pyodide/README.md#licenses).
