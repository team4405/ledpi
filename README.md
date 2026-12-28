# LED Pi

The LEDs on Team 4405's robot. The robot code picks a mode, and students write a pattern that decides how that mode looks.

You can change a pattern in a web page and see it on a drawing of the strip. The page runs the same Python files that the tests check.

## Guides

| You want to | Guide |
| --- | --- |
| Change how a mode looks, with only a browser | [Your first pattern](docs/first-pattern.md) |
| Show something new | [Add a mode](docs/add-a-mode.md) |
| Get ready for a new game | [Start a season repo](docs/start-a-season-repo.md) |
| Keep this year's fixes for next year | [End of the season](docs/end-of-season.md) |
| Make a working LED Pi from a new SD card | [Set up an LED Pi](docs/set-up-led-pi.md) |
| Get your changes on the robot | [Put the code on the LED Pi](docs/deploy.md) |

The rest of this page explains how each part works.

## Open the simulator

If your repo has a simulator site, its address is on the repo's page on GitHub, under **About**. Then you need only a browser. You can always open the simulator from a copy of the repo too, and these steps show how.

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

To hand in a pattern, you need internet and a GitHub account. [Your first pattern](docs/first-pattern.md#hand-it-in) has every step.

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
- The red, green or blue moves by at least 25% of that without a stop, at once or in a fade.

A slow fade, a rainbow or a slow chase flashes only a few times each second at most, so it isn't a problem. A rainbow from `rainbow` is too fast if `seconds` is less than about 0.6. One that you make from smooth waves, such as with `math.cos`, has fewer clear changes, so it may go faster. `season_check/flashing.py` has the details.

The simulator shows the estimate, and tells you when the current limit dims your pattern. To use less current, light fewer LEDs, use darker colors, or give `rainbow` a lower `brightness`. The estimate counts about 20 mA for each color at full brightness in an LED, plus about 1 mA for every LED, even a dark one.

All three limits are in `engine/limits.py`. Only a mentor changes them. A pattern that sets those numbers changes nothing. The LED Pi also checks every frame again, outside the Python that runs the patterns. So even a pattern that is written to change the engine's own code can't break the limits on brightness and current there. Nothing on the LED Pi stops fast flashing, so someone still has to read each pattern before it goes on the robot.

### If your pattern has a mistake

The strip shows the plain alliance color, and the other modes still work. Under the pattern, the simulator shows a message that names the pattern and the line. Fix that line, and your pattern comes back.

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

- **A problem** has to be fixed. A mode has no pattern, a pattern has no mode, a mode's name is repeated or doesn't work in Java, [the Java file](#connect-the-robot-code) doesn't match the mode list, a section has no good place in the drawing, or the settings have a mistake. Or a pattern crashes, never draws, never ends, flashes too fast, uses too much memory, or needs a file or a part of Python that the simulator doesn't have.
- **A warning** is something to know. The current limit dims the pattern, so it looks darker on the robot.

Each one names the file, the line if there is one, and what to do. The same command runs on every pull request and after every merge, and the log of that check lists every problem.

It draws the first 30 seconds of each pattern, then ten short looks in the next half hour, and 5 more seconds from an hour later. It can't find:

- a problem that shows only at another time;
- fast flashing in a pattern that reads the computer's own clock. Use `time` instead;
- on Windows, memory that a pattern takes after its first frame. The check of a pull request finds it;
- very dim blinking, because a change under 10% of the brightest an LED may be doesn't count as a flash.

## Try the LEDs on a laptop

You can run the same program as the LED Pi on your laptop, with no robot and no strip. A **pretend robot** sends the modes, and a **pretend strip** in the terminal shows the colors.

You need Python 3.10 or newer. Set up once, with internet. This makes a private folder for the package that talks to the robot.

On Mac or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows, in Command Prompt:

```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

After that, you don't need internet:

1. Open a terminal in the repo's folder. Run the `activate` line again if this is a new terminal.
2. Start the pretend robot:

   ```sh
   python pretend_robot.py
   ```

3. Open a second terminal, run the `activate` line there too, and start the LEDs:

   ```sh
   python run_leds.py --pretend-strip --robot 127.0.0.1
   ```

4. In the first terminal, type a mode's number or name, such as `READY`, and press Enter. Type `red` or `blue` to change the alliance. Watch the strip in the second terminal.
5. Type `quit` in the first terminal. The strip shows the slow white pulse for no connection. Start the pretend robot again, and the LEDs connect by themselves.

To stop either one, press Ctrl+C. After you change a file, start `run_leds.py` again.

| Option | What it does |
| --- | --- |
| `python run_leds.py --pretend-strip` | Draws the strip in the terminal, in place of [the real one](#the-real-strip) |
| `python run_leds.py --robot ADDRESS` | Connects to this address, not the one in `season/settings.py` |
| `python run_leds.py --section-test` | Shows each section in its own color. It needs no robot |
| `python pretend_robot.py --share` | Lets a real LED Pi on the same network connect to your laptop |

### What the LED Pi does

- **It draws 50 frames per second.** If a pattern needs longer, the strip keeps the last frame until the next one is ready, and the log says that the pattern is slow.
- **It never waits for the robot.** It keeps trying to connect. If the robot stops, the no connection pattern shows at once. If the network fails without a word, that takes about a second.
- **It never shows an old mode as if it were new.** After it connects again, no connection stays until the robot sends a mode.
- **A pattern can't stop it.** Patterns run in a Python of their own. If one never ends, the strip shows the fallback, and that Python is started again after 5 seconds. If the robot has asked for another mode by then, it takes only 1 second. The same happens at once if a pattern makes Python stop, or if the patterns use more than 256 MB of memory (only the LED Pi and other Linux computers limit the memory). Programs that a pattern started end with it, except on Windows.
- **It goes dark when you stop it.**

It writes every problem in the terminal, with the pattern's name. For a crash, it also gives the line. If the same thing keeps happening, it writes that again only the 10th time, the 100th time and so on. [Check your season](#check-your-season) to find the line of a pattern that never ends.

### The settings

`season/settings.py` has the robot's address, the pin that sends the colors to the strip, the kind of chip in its LEDs, and its color order. Brightness isn't here, because only [the limits](#the-limits) decide it. Ask a mentor before you change a setting.

### The real strip

Without `--pretend-strip`, the program uses the real strip. [Set up an LED Pi](docs/set-up-led-pi.md) has every step, from a new SD card to the first pattern. One script installs the packages, turns off the analog audio, which uses the same hardware as the strip, and makes the program start by itself.

The program has to start as root. As soon as the strip has started, it becomes an ordinary user who can't log in, so patterns never run as root. The mode list, the layout and the settings are read before that, so [only root can change them](docs/adr/0005-only-root-writes-the-led-pis-code.md) on the LED Pi.

It works on most versions of the Raspberry Pi 4 Model B, and not on a Raspberry Pi 5. If the package doesn't know the board, the program says so. `led_pi/real_strip.py` is the only file that uses the strip's hardware. The tests use a pretend package in its place, so only the bench test shows that a real strip works.

### What the robot sends

The robot is the NetworkTables server, and the LED Pi is a client. The robot code publishes three topics. Each one is a string.

| Topic | Value |
| --- | --- |
| `/LEDs/mode` | A name from `season/modes.py`, such as `READY`, with the same capital letters |
| `/LEDs/alliance` | `red` or `blue`, in small letters. Send `unknown` until the robot knows its alliance |
| `/LEDs/modeListVersion` | The version of the robot's copy of the mode list |

The names are also in `led_pi/topics.py` and `java/leds/Leds.java`. Change them in all three places. [Connect the robot code](#connect-the-robot-code) has Java code that sends them.

## Put the code on the LED Pi

One command checks your code, puts it on the LED Pi and starts it. You need Python 3.10 or newer, and you don't need internet. Use your own username on the LED Pi in place of `NAME`.

| Your computer | Command |
| --- | --- |
| Windows | `py deploy.py NAME@ledpi.local` |
| Mac or Linux | `python3 deploy.py NAME@ledpi.local` |

1. If it asks for a password, type the one of the LED Pi and press Enter. It can ask twice.
2. Wait for `The new version runs.` If the new version doesn't start, the last good version runs again, and the command says so.

You get a warning if the code isn't committed or merged yet, and you can still deploy it. Add `--show-version` to see which version the LED Pi has now.

[Put the code on the LED Pi](docs/deploy.md) has every step, and what to do if something goes wrong.

## Connect the robot code

The folder `java/leds` has two Java files for the robot code:

| File | What it is |
| --- | --- |
| `LedMode.java` | Every mode and the mode list's version. A command makes it, so don't change it by hand |
| `Leds.java` | An example that picks one mode and sends it |

They need WPILib 2027. We test them with the version `2027.1-1.0-beta`.

### Add them to the robot code

1. Copy the whole folder `java/leds` into the robot code's folder `src/main/java`. The robot code then has `src/main/java/leds/Leds.java`. You don't have to change the `package` line.
2. In `Robot.java`, add `import leds.Leds;` at the top.
3. Make one `Leds`, and call `update` in `robotPeriodic`:

   ```java
   private final Leds leds = new Leds();

   @Override
   public void robotPeriodic() {
     leds.update(isAiming, isReady);
   }
   ```

   `isAiming` and `isReady` are yours. Each one is `true` or `false`, and your code knows when the robot is aiming or ready.

### Choose which mode wins

The method `pickMode` in `Leds.java` is the only place that picks a mode. It looks at one thing after another, and the first one that fits wins. To add a mode, add an `if` at the right place. [Add a mode](docs/add-a-mode.md#change-the-robot-code) shows how.

Make your changes in the robot code's copy of `Leds.java`, and set `LOW_BATTERY_VOLTS` for your robot there. The copy in this repo stays an example. Change it only if a mode that it uses gets another name or goes away.

| Order | Mode | When |
| --- | --- | --- |
| 1 | `LOW_BATTERY` | The robot has been disabled, with a low voltage, for 2 seconds |
| 2 | `DISABLED` | The robot is disabled |
| 3 | `READY` | `isReady` is true |
| 4 | `AIMING` | `isAiming` is true |
| 5 | `AUTO` | The robot drives by itself |
| 6 | `TELEOP` | Nothing above fits |

Smooth `isReady` and `isAiming` before you give them to `update`. `Leds.java` sends a change at once, so if one of them flickers between true and false, the whole strip flickers between two modes. [The check](#check-your-season) can't find that, because it looks at one mode at a time. WPILib's `Debouncer` can do this: its answer is true only after something has stayed true for a while. In `Leds.java`, `lowForLong` is an example of how to use one. How long to wait depends on your robot, so try it.

### After the mode list changes

Make `LedMode.java` again with `make_java.py`, which needs Python 3.10 or newer and no internet. Hand it in with your change, and copy only that file into the robot code. [Add a mode](docs/add-a-mode.md) has every step, also for a mode that gets another name or goes away.

[The check](#check-your-season) fails if `LedMode.java` doesn't match the mode list. If the robot code uses a mode that is gone, it doesn't compile, and Java shows you the line.

A test here compiles this repo's `Leds.java` too. If it fails because a mode is gone, change that name in `java/leds/Leds.java`. The tests that run the example are only for the starter's modes, so they are skipped after that.

The version is a short code that is made from the names of the modes. The order of the modes doesn't change it, because the robot sends a name. Comments and spacing don't change it either.

If the robot has another version than the LED Pi, the LED Pi writes a warning in its log. It also does that if the robot sends a mode, but no version for 5 seconds. Every mode that is in both lists still works.

## Run the tests

You need Python 3.12 or newer. Set up once. This makes private folders for the test tools, so nothing else on your computer changes except a browser that the tests use. Two of the folders are only for a few tests:

- `.venv-2027` is for the test that acts as a robot with the 2027 control system.
- `.wpilib-2027` is for the test that compiles the Java files with WPILib 2027. That test also needs Java 25. The tests that run `Leds.java` need Java 17 or newer. The tests use the Java in `JAVA_HOME`. Without that, they use the one that the command `javac` starts.

If one of these is missing, its tests are skipped on your computer. On Windows, the tests of `set_up_led_pi.sh` and `deploy.py` are skipped too. Some tests of the guides need [Git](https://git-scm.com/downloads), and one of them needs a clone, not a download. They all run on a pull request.

A season repo skips the tests that fit only the starter, also on a pull request. These are some tests of the guides, and the tests of the example `Leds.java` if that file uses other modes.

On Mac or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m venv .venv-2027
.venv-2027/bin/python -m pip install -r requirements-2027.txt
curl --config tests/wpilib-2027.txt
```

On Windows, in Command Prompt:

```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m venv .venv-2027
.venv-2027\Scripts\python -m pip install -r requirements-2027.txt
curl --config tests/wpilib-2027.txt
```

Then run every test with one command:

```sh
python -m unittest
```

In a new terminal, run the `activate` line again first. The same tests run on every pull request and after every merge.

## Find your way around

| Folder | What is in it |
| --- | --- |
| `season/` | The mode list, the layout, the patterns and the LED Pi's settings. This is the part students edit |
| `engine/` | The shared code that turns a mode into LED colors, and the limits |
| `simulator/` | The web page |
| `simulate.py` | The command that opens the simulator |
| `check.py` | The command that checks the season |
| `season_check/` | How the check works |
| `java/leds/` | The Java files for the robot code |
| `make_java.py` | The command that makes `LedMode.java` from the mode list |
| `run_leds.py` | The program that runs the LEDs, on the LED Pi or on a laptop |
| `led_pi/` | How that program works |
| `set_up_led_pi.sh` | The script that [sets up an LED Pi](docs/set-up-led-pi.md) |
| `deploy.py` | The command that [puts the code on the LED Pi](docs/deploy.md) |
| `deploying/` | How that command works |
| `pretend_robot.py` | The command that acts as the robot |
| `tests/` | The tests |
| `docs/` | The [guides](#guides), and why we made our main choices |
| `netlify.toml` | The settings for the simulator's site on Netlify, if your repo has one |

[CONTEXT.md](CONTEXT.md) explains the words we use.

## License

[MIT](LICENSE). The Python runtime in `simulator/vendor/pyodide/` has [its own licenses](simulator/vendor/pyodide/README.md#licenses).

The name and the logo of our team aren't part of the MIT license. Are you from another team? Then put your own in these places before you use the simulator:

- **Logo:** `logo.svg` and `icon.svg` in `simulator/branding/`. The first `<svg>` in `logo.svg` needs `id="logo"` and a `viewBox`. Use `fill="currentColor"` for black or white parts, so they show in both light and dark mode.
- **Names:** the `<header>` in `simulator/index.html`. Change the `aria-label` too. You don't see it on the page, but screen readers read it.
- **Colors:** the first lines of `simulator/simulator.css`. A test fails if one is hard to see.
