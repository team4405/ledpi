"""Tests for check.py, the command that says whether a season is safe to use."""

import ast
import os
import shutil
import signal
import subprocess
import sys
import unittest

from engine import Mistake
from season_check.places import check_places
from tests.pretend_github import read_as_github
from tests.season_commands import ON_A_LAPTOP, REPO, SeasonCommandTest
from tests.seasons import write_season

RING = {"name": "ring", "leds": 3, "center": (5, 5), "radius": 2}
SIDE = {"name": "side", "leds": 5, "start": (0, 0), "end": (0, 9)}
LAYOUT = [RING, SIDE]
DRAW = "def draw(strip, alliance, time):\n"
GOOD = f"{DRAW}    strip.fill(alliance.color)\n"


class CheckTest(SeasonCommandTest):
    def check(self, patterns, **files):
        """Check a season with these patterns. Return the exit code and what the command says.

        files: the text of a file that replaces the usual one, such as modes="MODES = 5".
        """
        write_season(self.season, LAYOUT, patterns)
        for name, source in files.items():
            # With the invisible mark that some Windows editors put first.
            (self.season / f"{name}.py").write_text(source, encoding="utf-8-sig")
        if "modes" not in files:  # Without this, the Java file would be a problem too.
            self.make_java()
        return self.run_command("check.py")

    def test_a_good_season_is_safe(self):
        code, text = self.check({"AUTO": GOOD, "READY": GOOD})

        self.assertEqual(code, 0, text)
        self.assertIn("The season is safe to use.", text)
        self.assertNotIn("Problem", text)

    def test_every_broken_pattern_is_listed_with_its_line(self):
        code, text = self.check(
            {
                "GOOD": GOOD,
                "TYPO": f"{DRAW}    strip.fil((0, 255, 0))\n",
                "UNREADABLE": "def draw(strip, alliance, time)\n    pass\n",
                "LATE": f"{DRAW}    strip.fill((time * 10, 0, 0))\n",
                "HOURS": f"{DRAW}    strip.fill((time / 14, 0, 0))\n",
                "BLUE": f"{DRAW}    if alliance.name == 'blue':\n        1 / 0\n",
                "UNKNOWN": f"{DRAW}    alliance.name.upper()\n",
                "TWO": f"{DRAW}    if time > 5:\n        oops\n    [][int(1 - time)]\n",
                "FOREVER": f"{DRAW}    while time > 2:\n        strip.fill((0, 255, 0))\n",
                "C_CODE": f"{DRAW}    sum(range(10**13))\n",
                "PACKAGE": f"import playwright\n{GOOD}",
                "LOADING": "while True:\n    pass\n",
                "STOPS": f"{DRAW}    import os\n    os._exit(0)\n",
                "EXITS": f"{DRAW}    exit()\n",
                "SLOW": f"from time import sleep\n{DRAW}    sleep(0.04)\n",
                "PRINTS": f"print('Hello')\n{GOOD}    print('{{', flush=True)\n",
                # In the same Python, this would break every pattern that uses fill.
                "SPOILS": "from engine.strip import Leds\nLeds.fill = None\n"
                f"{DRAW}    strip.chase(alliance.color, time)\n",
            }
        )

        self.assertEqual(code, 1, text)
        # The engine explains most mistakes, and tests/test_mistakes.py checks its words.
        for place, words in [
            ("typo.py, line 2", "The TYPO pattern"),
            ("unreadable.py, line 1", "The UNREADABLE pattern"),
            ("late.py, line 2", "It first happens when time is 25."),
            ("hours.py, line 2", "It first happens when time is 3600."),
            ("blue.py, line 3", "It happens when the alliance is blue."),
            ("unknown.py, line 2", "It happens when the alliance isn't known yet."),
            ("two.py, line 3", "It first happens when time is 6."),
            ("two.py, line 4", "The TWO pattern"),
            ("forever.py, line ", "The FOREVER pattern took too long."),
            ("loading.py, line ", "The LOADING pattern took too long."),
            ("slow.py, line 3", "a line that waits, such as sleep."),
            ("c_code.py, line 2", "The C_CODE pattern took too long."),
            ("stops.py", "The STOPS pattern made Python stop."),
            ("exits.py, line 2", "The EXITS pattern"),
            # The LED Pi doesn't have the packages that the tests use.
            ("package.py, line 1", "The PACKAGE pattern"),
        ]:
            with self.subTest(place=place, words=words):
                self.assertIn(words, self.problem_at(f"patterns/{place}", text))
        self.assertIn("It has 15 problems.", text)
        self.assertNotIn("good.py", text)
        self.assertNotIn("prints.py", text)
        self.assertNotIn("spoils.py", text)

    def test_mistakes_in_the_settings_are_problems(self):
        for source, place, words in [
            ("ROBOT_ADDRESS = 10.44.5.2\n", "settings.py, line 1", "Python can't read this line."),
            ("DATA_PIN = 18\n", "settings.py", "ROBOT_ADDRESS must be an address in quotes"),
            ("while True:\n    pass\n", "settings.py, line ", "The settings file took too long."),
        ]:
            with self.subTest(source=source):
                code, text = self.check({"AUTO": GOOD}, settings=source)

                self.assertEqual(code, 1, text)
                self.assertIn(words, self.problem_at(place, text))
                self.assertIn("It has 1 problem.", text)

    def test_modes_and_patterns_that_do_not_match(self):
        write_season(self.season, LAYOUT, {"AUTO": GOOD, "REDY": GOOD, "AIMING (1)": GOOD})
        # The LED Pi can't find this one, even if a laptop can.
        (self.season / "patterns" / "Slow.py").write_text(GOOD, encoding="utf-8")

        code, text = self.check(
            {"Teleop": GOOD, "TELEOP": GOOD},
            modes="""\
MODES = [
    "AUTO",
    "READY",
    "Teleop",
    "AUTO",
    "TELEOP",
    "2AIM",
    "TWO WORDS",
    "",
    "new",
    "true",
    "_",
    5,
    None,
    "SLOW",
]
""",
        )

        self.assertEqual(code, 1, text)
        for place, words in [
            ("modes.py, line 3", "The mode 'READY' has no pattern."),
            ("modes.py, line 3", "It needs the file season/patterns/ready.py. Did you mean 'redy.py'?"),
            ("modes.py, line 5", "The mode 'AUTO' is in the list more than once."),
            ("modes.py, line 6", "The modes 'Teleop' and 'TELEOP' have the same pattern, teleop.py."),
            ("modes.py, line 7", "'2AIM' can't be a mode's name."),
            ("modes.py, line 8", "'TWO WORDS' can't be a mode's name."),
            ("modes.py, line 9", "'' can't be a mode's name."),
            ("modes.py, line 10", "Java uses 'new' for something else."),
            ("modes.py, line 11", "Java uses 'true' for something else."),
            ("modes.py, line 12", "Java uses '_' for something else."),
            ("modes.py\n", "Each mode is a name in quotes. This one is 5."),
            ("modes.py\n", "Each mode is a name in quotes. This one is None."),
            ("modes.py, line 15", "season/patterns/slow.py. Did you mean 'Slow.py'?"),
            ("patterns/Slow.py", "Did you mean 'slow.py'?"),
            ("patterns/redy.py", "No mode uses redy.py"),
            ("patterns/redy.py", "Did you mean 'ready.py'?"),
            ("patterns/aiming (1).py", "No mode uses aiming (1).py"),
        ]:
            with self.subTest(place=place, words=words):
                self.assertIn(words, self.problem_at(place, text))

    def test_a_problem_in_the_mode_list_does_not_hide_a_broken_pattern(self):
        broken = f"{DRAW}    oops\n"
        for modes, words in [
            ("MODES = ['AUTO', 'AUTO']", "'AUTO' is in the list more than once."),
            ("MODES = []", "The mode list is empty."),
            ("MODES = 5", "This file needs a list named MODES."),
            ("while True: pass", "This file needs a list named MODES."),
            ("import season.patterns.auto\nMODES = ['AUTO']", "This file can have only the list MODES."),
        ]:
            with self.subTest(modes=modes):
                code, text = self.check({"AUTO": broken}, modes=modes)

                self.assertEqual(code, 1, text)
                self.assertIn(words, self.problem_at("modes.py", text))
                self.assertIn("The AUTO pattern has a mistake", text)

    def test_a_problem_in_the_layout(self):
        for layout, all_words in [
            (
                "LAYOUT = [{'name': 'ring'}, {'leds': 2}]",
                ["The section 'ring' needs \"leds\"", "Section 2 needs a name in quotes."],
            ),
            ("LAYOUT = []", ["The layout is empty. Add at least one section."]),
            ("while True: pass", ["This file needs a list named LAYOUT."]),
        ]:
            with self.subTest(layout=layout):
                code, text = self.check({"AUTO": GOOD}, layout=layout, modes="MODES = ['AUTO', 'AUTO']")

                self.assertEqual(code, 1, text)
                for words in [*all_words, "The patterns weren't drawn"]:
                    self.assertIn(words, self.problem_at("layout.py", text))
                self.assertIn("'AUTO' is in the list more than once.", text)

    def test_every_section_needs_a_place_in_the_drawing(self):
        # Without one, the simulator can't start.
        layout = [{"name": "ring", "leds": 2}, SIDE, {**SIDE, "name": "dot", "end": (0, 0)}]
        code, text = self.check({"AUTO": f"{DRAW}    oops\n"}, layout=f"LAYOUT = {layout}")

        self.assertEqual(code, 1, text)
        words = self.problem_at("layout.py", text)
        self.assertIn("The section 'ring' needs a place in the drawing", words)
        self.assertIn("The section 'dot' is a line, so it can't start and end at the same", words)
        self.assertNotIn("'side'", words)
        # Drawing a pattern needs no places, so this hides nothing.
        self.assertIn("The AUTO pattern has a mistake", text)

    def test_a_place_that_the_simulator_cannot_draw(self):
        for place in [
            {"start": (0, 0)},
            {"start": (0, 0), "end": 5},
            {"start": (0, 0), "end": ("a", 0)},
            {"start": (0, 0), "end": (1, 2, 3)},
            {"start": (0, 0), "end": (True, 0)},
            {"start": (0, 9), "end": [0.0, 9]},
            {"center": (0, 0)},
            {"center": (0, 0), "radius": 0},
            {"center": (0, 0), "radius": "5"},
            {"center": 5, "radius": 5},
        ]:
            with self.subTest(place=place), self.assertRaisesRegex(Mistake, "^The section 'a' .*$"):
                check_places([{"name": "a", "leds": 2, **place}, SIDE])

        check_places([RING, SIDE, {"name": "one LED", "leds": 1, "start": (0, 0), "end": (0, 0)}])

    def test_a_pattern_can_use_only_what_the_simulator_has(self):
        gold = "GOLD = (255, 180, 0)\n"
        helpers = self.season / "patterns" / "helpers"
        helpers.mkdir(parents=True)
        for file in [self.season / "colors.py", self.season / "__init__.py", helpers / "colors.py"]:
            file.write_text(gold, encoding="utf-8")
        draw = f"\n{DRAW}    strip.fill((9, 9, 9))\n"
        code, text = self.check(
            {
                "EXTRA": f"from season.colors import GOLD{draw}",
                "LATE_EXTRA": f"{DRAW}    from season import colors\n",
                "PACKAGE": f"from season import GOLD{draw}",
                "FOLDER": f"from season.patterns.helpers.colors import GOLD{draw}",
                "PYTHON": f"import sqlite3{draw}",
                "LED_PI": f"import led_pi.settings{draw}",
                "CHECK": f"from season_check import flashing{draw}",
                "OTHER": f"from season.patterns.good import draw{draw}",
                "MODES_TOO": f"import season.modes, engine.limits, random, colorsys{draw}",
                "GOOD": GOOD,
            }
        )

        self.assertEqual(code, 1, text)
        for file, name in [
            ("extra.py, line 1", "season.colors"),
            ("late_extra.py, line 2", "colors"),
            ("package.py, line 1", "GOLD"),
            ("folder.py, line 1", "season.patterns.helpers"),
            ("python.py, line 1", "sqlite3"),
            ("led_pi.py, line 1", "led_pi"),
            ("check.py, line 1", "season_check"),
        ]:
            with self.subTest(file=file):
                self.assertIn(name, self.problem_at(f"patterns/{file}", text))
        self.assertIn(
            "Python can't find 'season.colors'. You can use only what the simulator's Python has.",
            text,
        )
        self.assertIn("It has 7 problems.", text)

    def test_a_pattern_that_uses_too_much_memory(self):
        code, text = self.check(
            {
                "ONCE": f"BIG = bytearray(300_000_000)\n{GOOD}",
                "A_LOT": f"BIG = bytearray(100_000_000)\n{GOOD}",
            }
        )

        self.assertEqual(code, 1, text)
        words = self.problem_at("patterns/once.py", text)
        self.assertIn("The ONCE pattern used too much memory.", words)
        self.assertIn("It has 1 problem.", text)

    @unittest.skipIf(os.name == "nt", "Windows finds only what the first frame needs.")
    def test_a_pattern_that_takes_much_memory_later(self):
        # The LED Pi has room for 268 MB, with Python itself.
        lines = "global kept\n    if time > 2 and not kept:\n        kept = b'1' * "
        code, text = self.check(
            {
                "LATER": f"kept = None\n{DRAW}    {lines}280_000_000\n",
                "LATER_BUT_LESS": f"kept = None\n{DRAW}    {lines}200_000_000\n",
            }
        )

        self.assertEqual(code, 1, text)
        words = self.problem_at("patterns/later.py", text)
        self.assertIn("The LATER pattern used too much memory.", words)
        self.assertIn("It has 1 problem.", text)

    @unittest.skipUnless(sys.platform == "linux", "Only Linux can limit the memory.")
    def test_a_pattern_that_keeps_taking_memory(self):
        code, text = self.check(
            {
                "BIG_PARTS": f"kept = []\n{DRAW}    kept.append(bytearray(500_000))\n",
                "SMALL_PARTS": f"kept = []\n{DRAW}    kept.append([[n] for n in range(9000)])\n",
            }
        )

        self.assertEqual(code, 1, text)
        for mode in ["BIG_PARTS", "SMALL_PARTS"]:
            with self.subTest(mode=mode):
                words = self.problem_at(f"patterns/{mode.lower()}.py", text)
                self.assertIn(f"The {mode} pattern used too much memory.", words)

    def test_a_pattern_that_flashes_too_fast(self):
        white = "strip.fill((255, 255, 255))"
        on_off = "strip['side'].fill((90, 90, 90) if {} else (0, 0, 0))"
        steps = "strip.fill([(255, 0, 0), (0, 255, 0), (0, 0, 255)][int(time * {}) % 3])"
        # On and off, but each edge is a fade of 0.03 seconds.
        soft = (
            "part = time * {0} % 1; edge = 0.03 * {0}; "
            "strip['side'].fill([250 * max(0, min(1, part / edge, 1 - (part - 0.5) / edge))] * 3)"
        )
        # One color after another. Every change is a fade, and the next one begins at once.
        soft_colors = (
            "colors = [(250, 0, 0), (250, 250, 0), (0, 250, 0), (0, 0, 250)]; "
            "place, part = divmod(time * {}, 1); "
            "old, new = colors[int(place) % 4], colors[int(place + 1) % 4]; "
            "strip.fill([a + (b - a) * part for a, b in zip(old, new)])"
        )
        too_fast = {
            "ON_OFF": on_off.format("time * 6 % 1 < 0.5"),
            "A_BIT_TOO_FAST": on_off.format("time * 5.2 % 1 < 0.5"),
            # As fast as the check looks, and twice and half as fast.
            "HIDDEN_100": on_off.format("(time * 100 + 0.25) % 1 < 0.5"),
            "HIDDEN_200": on_off.format("(time * 200 + 0.25) % 1 < 0.5"),
            "HIDDEN_50": on_off.format("(time * 50 + 0.25) % 1 < 0.5"),
            "SHORT": on_off.format("time * 10 % 1 < 0.05"),
            "EVERY_FRAME": "n.append(0); " + on_off.format("len(n) % 2"),
            "DIM": "strip['side'].fill((40, 40, 40) if time * 6 % 1 < 0.5 else (10, 10, 10))",
            "RED_BLUE": "strip['side'].fill((255, 0, 0) if time * 6 % 1 < 0.5 else (0, 0, 255))",
            "THREE_COLORS": steps.format(12),
            "RANDOM": "strip.fill([random.randrange(256) for part in range(3)])",
            "FAST_PULSE": "strip['side'].pulse((255, 90, 0), time, seconds=0.15)",
            "FAST_CHASE": "strip['side'].chase((0, 255, 0), time, speed=60)",
            "FAST_RAINBOW": "strip['side'].rainbow(time, seconds=0.1)",
            "SMOOTH_RED_BLUE": (
                "wave = (1 + math.sin(time * 40)) / 2; strip.fill((120 * wave, 0, 120 - 120 * wave))"
            ),
            # Its brightness pulses 8 times each second, but no color is in every pulse.
            "CHANGING_PULSE": (
                "turns = time * 8; wave = (1 - math.cos(turns * 2 * math.pi)) / 2; "
                "strip.fill([120 * wave if int(turns) % 3 == part else 0 for part in range(3)])"
            ),
            "SOFT_EDGES": soft.format(5.3),
            "SOFT_COLORS": soft_colors.format(12),
            # Each step is a clear change, although three of them go the same way.
            "STAIRS": "strip.fill([85 * (int(time * 12) % 4)] * 3)",
            "LATE": "strip.fill((0, 0, 0)); time > 28 and int(time * 12) % 2 and " + white,
            "SOMETIMES": on_off.format("time % 45 > 35 and time * 10 % 1 < 0.5"),
            "AFTER_A_MATCH": on_off.format("time > 180 and time * 10 % 1 < 0.5"),
            "USES_THE_FALLBACK": (
                "from engine import built_in; "
                "int(time * 20) % 2 and built_in.fallback(strip, alliance, time)"
            ),
            "ONLY_BLUE": on_off.format("time * 6 % 1 < 0.5 and alliance.name == 'blue'"),
        }
        slow_enough = {
            "SOLID": white,
            "FIVE": on_off.format("time * 5 % 1 < 0.5"),
            "FIVE_COLORS": steps.format(10),
            "FIVE_PULSES": "strip.pulse((255, 90, 0), time, seconds=0.2)",
            "PULSE": "strip.pulse((255, 255, 255), time, seconds=0.5)",
            "RAINBOW": "strip.rainbow(time)",
            "QUICK_RAINBOW": "strip.rainbow(time, seconds=1)",
            # The same kind of fade, but it moves in small steps.
            "RAINBOW_IN_50_STEPS": "strip.rainbow(int(time * 50) / 50, seconds=0.85)",
            "RAINBOW_IN_40_STEPS": "strip.rainbow(int(time * 40) / 40, seconds=1)",
            "CHASE": "strip.chase((255, 0, 0), time)",
            "QUICK_CHASE": "strip.chase((255, 0, 0), time, speed=8, length=1, gap=1)",
            "THREE_SOFT_EDGES": soft.format(3),
            "FOUR_SOFT_EDGES": soft.format(4),
            "FIVE_SOFT_EDGES": soft.format(5),
            "FIVE_SOFT_COLORS": soft_colors.format(10),
            "SLOW_RAINBOW": "strip.rainbow(time, seconds=20)",
            "DARK_RAINBOW": "strip.rainbow(time, seconds=10, brightness=0.5)",
            "SLOW_PULSE": "strip.pulse((255, 90, 0), time, seconds=8)",
            "SLOW_FADE": "strip.fill([25 * abs(time % 20 - 10)] * 3)",
            "ONE_CHANGE": "strip.fill((255, 0, 0) if time > 20 else (0, 0, 255))",
            "FIVE_AT_ONCE": on_off.format("time % 2 < 0.5 and time * 10 % 1 < 0.5"),
        }
        code, text = self.check(
            {
                mode: f"import math, random\nn = []\n{DRAW}    {line}\n"
                for mode, line in {**too_fast, **slow_enough}.items()
            }
        )

        self.assertEqual(code, 1, text)
        for mode in too_fast:
            with self.subTest(too_fast=mode):
                part = self.problem_at(f"patterns/{mode.lower()}.py", text)
                self.assertIn(f"The {mode} pattern flashes too fast in ", part)
                self.assertIn("The limit is 5 flashes in one second.", part)
        for mode in slow_enough:
            with self.subTest(slow_enough=mode):
                self.assertNotIn(f"/{mode.lower()}.py", text)
        self.assertIn("in the section 'side'.", self.problem_at("patterns/on_off.py", text))
        self.assertIn("in the sections 'ring', 'side'.", self.problem_at("patterns/random.py", text))
        self.assertIn("the alliance is blue.", self.problem_at("patterns/only_blue.py", text))
        self.assertIn("at least 6 times", self.problem_at("patterns/on_off.py", text))

    def test_a_dimmed_pattern_is_a_warning(self):
        layout = f"LAYOUT = {[{**RING, 'leds': 26}, {**SIDE, 'leds': 100}]}"
        code, text = self.check(
            {
                "AUTO": GOOD,
                "WHITE": f"{DRAW}    strip.fill((255, 255, 255))\n",
                "UNKNOWN": f"{DRAW}    if alliance.name is None:\n"
                "        strip.fill((200, 200, 200 if time > 29 else 0))\n",
            },
            layout=layout,
        )

        self.assertEqual(code, 0, text)
        self.assertIn("The season is safe to use. It has 2 warnings.", text)
        white = self.problem_at("patterns/white.py", text)
        self.assertIn("Warning", white)
        self.assertIn("The WHITE pattern needs 3.90 A. The limit is 2 A.", white)
        self.assertNotIn("alliance", white)
        unknown = self.problem_at("patterns/unknown.py", text)
        self.assertIn("The UNKNOWN pattern needs 3.10 A.", unknown)
        self.assertIn("It happens when the alliance isn't known yet.", unknown)

    def test_flashes_that_only_the_current_limit_makes(self):
        # The ring never changes, but the side makes the whole strip dimmer and brighter.
        code, text = self.check(
            {
                "AUTO": f"{DRAW}    strip.fill((255, 255, 255))\n"
                "    if int(time * 12) % 2:\n"
                "        strip['side'].fill((0, 0, 0))\n"
            },
            layout=f"LAYOUT = {[{**RING, 'leds': 20}, {**SIDE, 'leds': 100}]}",
        )

        self.assertEqual(code, 1, text)
        self.assertIn("flashes too fast in the sections 'ring', 'side'.", text)

    def test_the_built_in_patterns_and_the_fallback_are_checked_too(self):
        path = self.repo / "engine" / "built_in.py"
        fast = "strip.fill(WHITE if time * 8 % 1 < 0.5 else (0, 0, 0))"
        source = path.read_text(encoding="utf-8")
        for name in ["no_connection", "unknown_mode", "fallback"]:
            source += f"\n\ndef {name}(strip, alliance, time):\n    {fast}\n"
        path.write_text(source, encoding="utf-8")

        code, text = self.check({"AUTO": GOOD})

        self.assertEqual(code, 1, text)
        for owner in ["'no connection' pattern", "'unknown mode' pattern", "fallback"]:
            self.assertIn(f"The {owner} flashes too fast", text)
        self.assertIn(": engine/built_in.py\n", text)
        self.assertIn("Students don't write this one, so tell a mentor.", text)
        self.assertIn("It has 3 problems.", text)

    def test_a_built_in_pattern_that_never_ends(self):
        path = self.repo / "engine" / "built_in.py"
        source = path.read_text(encoding="utf-8")
        lines = {}
        for name in ["no_connection", "unknown_mode", "fallback"]:
            source += f"\n\ndef {name}(strip, alliance, time):\n    while time > 1: pass\n"
            lines[name] = len(source.splitlines())
        path.write_text(source, encoding="utf-8")

        # This also checks the time. The last safety stop needs 3 minutes, and run_command
        # waits for only one.
        code, text = self.check({"AUTO": GOOD, "BROKEN": f"{DRAW}    if time > 2:\n        oops\n"})

        self.assertEqual(code, 1, text)
        for name, owner in [
            ("no_connection", "'no connection' pattern"),
            ("unknown_mode", "'unknown mode' pattern"),
            ("fallback", "fallback"),
        ]:
            with self.subTest(name=name):
                self.assertIn(
                    f": engine/built_in.py, line {lines[name]}\n    The {owner} took too long.", text
                )
        # A pattern that crashes needs the fallback. That one still can't hide the mistake.
        self.assertIn("'oops'", self.problem_at("patterns/broken.py, line 3", text))
        self.assertIn("It has 4 problems.", text)

    def test_a_pull_request_shows_each_problem_at_its_line(self):
        write_season(
            self.season,
            LAYOUT,
            {
                "AUTO": f"{DRAW}    strip.fil((0, 255, 0))\n",
                "100%, SURE": GOOD,
            },
        )

        code, text = self.run_command("check.py", GITHUB_ACTIONS="true")

        self.assertEqual(code, 1, text)
        commands = [line for line in text.splitlines() if line.startswith("::error ")]
        self.assertEqual(len(commands), 2, text)
        self.assertTrue(
            commands[0].startswith(
                "::error file=season/modes.py,line=1,title=Season check::'100%25, SURE' can't be"
            ),
            commands[0],
        )
        self.assertTrue(
            commands[1].startswith(
                "::error file=season/patterns/auto.py,line=2,title=Season check::"
                "The AUTO pattern has a mistake on line 2 of auto.py.%0A"
            ),
            commands[1],
        )
        self.assertIn("The season isn't safe to use. It has 2 problems.", text)

    def test_text_from_a_season_is_never_a_command_to_github(self):
        lines = (
            "::error::one\n  ::add-mask::a\r::group::two\r\n\t::stop-commands::word\n::word::\n"
            "##[group]three\nfour ##[set-env name=PATH]five\n###[endgroup]\n::x::##[debug]six\n"
            "\x0b::group::\x0c::group::\x85::group::\u2028::group::seven\n%0A::group::eight"
        )
        patterns = {
            "RAISES": f"{DRAW}    raise ValueError({lines!r})\n",
            "UNREADABLE": "::group::nine\n",
            "OLD": "##[group]ten\n)\n##[endgroup]\n",
            "OLD_LINE": f"{DRAW}    oops  ##[group]eleven\n",
        }
        write_season(self.season, LAYOUT, patterns)
        self.make_java()
        if os.name != "nt":  # Windows doesn't allow these characters in a file's name.
            name = "a\n::group::b\r##[group]c, line=9::d.py"
            (self.season / "patterns" / name).write_text(GOOD, encoding="utf-8")

        code, text = self.run_command("check.py", GITHUB_ACTIONS="true")

        self.assertEqual(code, 1, text)
        commands, log, are_on = read_as_github(text)
        self.assertTrue(are_on, text)
        self.assertEqual({name for name, _, _ in commands}, {"error"}, text)
        self.assertEqual({more["title"] for _, more, _ in commands}, {"Season check"}, text)
        places = {more["file"]: more.get("line") for _, more, _ in commands}
        self.assertEqual(places["season/patterns/raises.py"], "2")
        self.assertEqual(places["season/patterns/old_line.py"], "2")
        self.assertIn(f"It has {len(commands)} problems.", text)
        if os.name != "nt":
            self.assertIn(f"season/patterns/{name}", places)
        # GitHub's page with the log reads this form too, even while commands are off.
        self.assertNotIn("##[", log)
        self.assertIn("four ## [set-env name=PATH]five", log)

    def test_text_from_a_season_is_not_a_command_if_the_check_itself_fails(self):
        path = self.repo / "engine" / "built_in.py"
        source = path.read_text(encoding="utf-8")
        source += "\n\ndef fallback(*values):\n    raise ValueError('\\n::group::a\\n##[group]b')\n"
        path.write_text(source, encoding="utf-8")
        write_season(self.season, LAYOUT, {"AUTO": GOOD})
        self.make_java()

        code, text = self.run_command("check.py", crashes=True, GITHUB_ACTIONS="true")

        self.assertEqual(code, 1, text)
        self.assertIn("The check itself has a mistake.", text)
        self.assertIn("\n::group::a\n", text)
        commands, log, are_on = read_as_github(text)
        self.assertEqual(commands, [], text)
        self.assertFalse(are_on, text)  # The text of an error can't come after they are on.
        self.assertNotIn("##[", log)

    @unittest.skipIf(os.name == "nt", "Windows can't send Ctrl+C to only one program.")
    def test_ctrl_c_stops_the_command(self):
        write_season(self.season, LAYOUT, {"AUTO": "while True:\n    pass\n"})
        command = subprocess.Popen(
            [*ON_A_LAPTOP, str(self.repo / "check.py")],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
        )
        self.addCleanup(command.stdout.close)
        self.addCleanup(command.wait, timeout=5)
        self.addCleanup(command.kill)
        self.assertIn("Checking the season.", command.stdout.readline())

        command.send_signal(signal.SIGINT)

        self.assertEqual(command.wait(timeout=20), 1)
        text = command.stdout.read()
        self.assertIn("The check was stopped", text)
        self.assertNotIn("safe to use", text)
        self.assertNotIn("Traceback", text)

    def test_a_folder_without_a_season(self):
        shutil.rmtree(self.season)

        code, text = self.run_command("check.py")

        self.assertEqual(code, 1, text)
        self.assertIn("Python can't find the file modes.py.", text)
        self.assertIn("Python can't find the file layout.py.", text)

    def problem_at(self, place, text):
        """Return what the command says about this file and line."""
        found = [part for part in text.split("\n\n") if f": season/{place}" in part]
        self.assertNotEqual(found, [], f"Nothing is about {place} in:\n{text}")
        return "\n".join(found)


class OldPythonTest(unittest.TestCase):
    def test_an_old_python_says_what_to_do(self):
        code = (
            "import runpy, sys; sys.version_info = (3, 9, 6, 'final', 0); "
            "runpy.run_path(sys.argv[1], run_name='__main__')"
        )
        done = subprocess.run(
            [sys.executable, "-c", code, str(REPO / "check.py")],
            capture_output=True,
            text=True,
            timeout=10,
        )

        self.assertEqual(done.returncode, 1)
        self.assertIn("This command needs Python 3.10 or newer. This is Python 3.9.", done.stderr)
        self.assertIn("https://www.python.org/downloads/", done.stderr)
        self.assertNotIn("Traceback", done.stderr)

    def test_an_old_python_can_read_the_whole_file(self):
        # It has to, before it can say that it is old. tests/test_simulate.py says more.
        for file in ["check.py", "make_java.py", "led_pi/__init__.py", "led_pi/needs.py"]:
            with self.subTest(file=file):
                source = (REPO / file).read_text(encoding="utf-8")

                ast.parse(source, feature_version=(3, 6))


if __name__ == "__main__":
    unittest.main()
