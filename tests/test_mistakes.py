"""Tests for the messages a student sees. The mistakes are ones that students really make."""

import tempfile
import unittest
from pathlib import Path

from engine import Engine, Mistake, load_season
from led_pi.settings import load_settings
from tests.seasons import write_season

LAYOUT = [
    {"name": "ring", "leds": 2},
    {"name": "left", "leds": 3},
    {"name": "right", "leds": 3},
]
DRAW = "def draw(strip, alliance, time):\n"


class MistakeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def message(self, source):
        """Return what the engine reports for a pattern file with this source."""
        write_season(self.folder, LAYOUT, {"LOW_BATTERY": source})
        engine = Engine(load_season(self.folder))
        return engine.draw("LOW_BATTERY", "red", connected=True, time=1.0).error

    def expect(self, source, line, words):
        """Check that the message names the pattern and this line, and uses these words."""
        message = self.message(source)
        self.assertIsNotNone(message)
        place = f"The LOW_BATTERY pattern has a mistake on line {line} of low_battery.py."
        self.assertEqual(message.splitlines()[0], place)
        self.assertIn(f"    {source.splitlines()[line - 1].strip()}\n", message)
        self.assertIn(words, message)

    def expect_in_draw(self, code, words):
        """Do the same for one line in the draw function."""
        with self.subTest(code=code):
            self.expect(f"GREEN = (0, 255, 0)\n\n\n{DRAW}    {code}\n", 5, words)

    def test_code_that_python_cannot_read(self):
        for source, line, words in [
            (f"{DRAW}    strip.fill((0, 255, 0)\n", 2, "A bracket on this line is never closed."),
            (f"{DRAW}    strip.fill((0, 255, 0)))\n", 2, "a closing bracket that has no partner"),
            (f"{DRAW}    strip.fill((0, 255, 0])\n", 2, "The brackets don't match, on this line or one above it."),
            ("def draw(strip, alliance, time)\n    pass\n", 1, "needs a colon (:) at its end"),
            (f"{DRAW}    strip.fill((0 255, 0))\n", 2, "A comma may be missing"),
            (f"{DRAW}    strip['ring].fill((0, 255, 0))\n", 2, "no closing quote mark"),
            (f"{DRAW}    strip[“ring”].fill((0, 255, 0))\n", 2, "Type it again here."),
            (f"{DRAW}    if time = 5:\n        pass\n", 2, "Use == to compare two values."),
            (f"{DRAW}strip.fill((0, 255, 0))\n", 2, "need four more spaces"),
            (f"{DRAW}    pass\n      pass\n", 3, "too many spaces at its start"),
            (f"{DRAW}    pass\n  pass\n", 3, "don't line up with the lines above it"),
            (f"{DRAW}\tif time:\n        pass\n", 3, "Use only spaces."),
            (
                f"{DRAW}    if time:\n        pass\n    else if alliance:\n        pass\n",
                4,
                "Python spells this elif, not else if.",
            ),
            ("dfe draw(strip, alliance, time):\n    pass\n", 1, "Python can't read this line."),
        ]:
            with self.subTest(source=source):
                self.expect(source, line, words)

    def test_a_name_that_python_does_not_know(self):
        for code, words in [
            ("strip.fill(GREN)", "Python doesn't know the name 'GREN'. Did you mean 'GREEN'?"),
            ("strip.fill(green)", "Did you mean 'GREEN'?"),
            ("srtip.fill(GREEN)", "Did you mean 'strip'?"),
            ("strip.fill((random.random(), 0, 0))", "Add this line at the top: import random"),
            ("strip.fill(red)", "If it is a color, add it at the top, such as red = (255, 0, 0)."),
            ("strip.fill(RED)", "If it is a color, add it at the top, such as RED = (255, 0, 0)."),
            ("strip.fill((sin(time), 0, 0))", "Add this line at the top: from math import sin"),
            ("if true: pass", "Did you mean 'True'?"),
            ("fill(GREEN)", "fill needs something to draw on, such as strip.fill(...)."),
            ("fill[GREEN]", "fill needs something to draw on, such as strip.fill(...)."),
            ("pulse(GREEN, time)", "such as strip.pulse(...)."),
            ("chase(GREEN, time)", "such as strip.chase(...)."),
            ("strip[ring].fill(GREEN)", "A section's name needs quotes, such as strip[\"ring\"]."),
        ]:
            self.expect_in_draw(code, words)

    def test_a_misspelled_function_is_not_taken_for_a_color(self):
        for code, words in [
            ("for led in rang(3): pass", "Did you mean 'range'?"),
            ("prnt(3)", "Did you mean 'print'?"),
            ("fil(GREEN)", "Did you mean 'fill'?"),
            ("pritn(3)", "Did you mean 'print'?"),
            ("rnage(3)", "Did you mean 'range'?"),
            ("roudn(3)", "Did you mean 'round'?"),
            ("flaot(3)", "Did you mean 'float'?"),
            ("itn(3)", "Did you mean 'int'?"),
            ("chsae(GREEN, time)", "Did you mean 'chase'?"),
        ]:
            self.expect_in_draw(code, words)

        # Each of these is close to the name of one of Python's own functions.
        for color in ["orange", "pink", "purple", "red", "white"]:
            for code in [f"strip.fill({color})", f"strip.fill({color})  # {color} (for now)"]:
                advice = f"If it is a color, add it at the top, such as {color} = (255, 0, 0)."
                self.expect_in_draw(code, advice)

    def test_a_called_name_that_is_not_close_to_a_function_gets_no_suggestion(self):
        for name in ["sleep", "wait", "randint", "blink", "color", "spin", "slide", "paint", "srt"]:
            words = f"Python doesn't know the name {name!r}. Check the spelling."
            self.expect_in_draw(f"{name}(3)", words)

    def test_a_students_own_function_is_suggested_unless_another_is_much_closer(self):
        for name, call, words in [
            ("flash_ring", "flash(3)", "Did you mean 'flash_ring'?"),
            ("distance", "dist(3)", "Did you mean 'distance'?"),
            ("change", "rang(3)", "Did you mean 'range'?"),
            ("paint", "prnt(3)", "Did you mean 'print'?"),
            ("around", "roud(3)", "Did you mean 'round'?"),
        ]:
            with self.subTest(call=call):
                self.expect(f"def {name}(x):\n    pass\n\n\n{DRAW}    {call}\n", 6, words)

    def test_a_color_is_not_suggested_for_a_name_that_is_called(self):
        source = f"ORANGE = (255, 100, 0)\n\n\n{DRAW}    for led in rang(3): pass\n"

        self.expect(source, 5, "Did you mean 'range'?")

    def test_a_file_with_a_half_finished_change_still_gets_an_explanation(self):
        source = f"{DRAW}    if time > 1:\n        rang(3)\n"
        write_season(self.folder, LAYOUT, {"AUTO": source})
        engine = Engine(load_season(self.folder))
        self.assertIsNone(engine.draw("AUTO", "red", connected=True, time=0.0).error)

        # The code from before is still running when someone saves this.
        path = self.folder / "patterns" / "auto.py"
        path.write_text(source + "    strip.fill((0, 255\n", encoding="utf-8")
        error = engine.draw("AUTO", "red", connected=True, time=2.0).error

        self.assertIn("Python doesn't know the name 'rang'.", error)

    def test_a_line_that_is_outside_draw_by_mistake(self):
        self.expect(f"{DRAW}    pass\nstrip.fill((0, 255, 0))\n", 3, "Only draw knows 'strip'.")

    def test_a_section_or_helper_that_does_not_exist(self):
        for code, words in [
            (
                'strip["lft"].fill(GREEN)',
                "There is no section named 'lft'. Did you mean 'left'? "
                "The sections are 'ring', 'left', 'right'.",
            ),
            ('strip("left").fill(GREEN)', 'Use square brackets for a section, such as strip["ring"].'),
            ('strip["left"][3].fill(GREEN)', "You can't pick one LED."),
            ("strip[0].fill(GREEN)", "There is no section named 0. The sections are"),
            ("strip.left.fill(GREEN)", 'A section needs brackets and quotes: strip["left"]'),
            ('strip["left"].fil(GREEN)', "There is no 'fil' here. Did you mean 'fill'?"),
            ("strip.blink(GREEN)", "You can use fill, chase, pulse, rainbow."),
            ("strip.fill(alliance.colour)", "Did you mean 'color'?"),
            ("time.sleep(1)", "A pattern can't wait."),
        ]:
            self.expect_in_draw(code, words)

    def test_setting_a_color_without_a_helper(self):
        for code in [
            'strip["left"] = GREEN',
            'strip["left"][0] = GREEN',
            "strip.color = GREEN",
            'strip["left"].color = GREEN',
            "strip.colors = [GREEN] * 8",
        ]:
            self.expect_in_draw(code, "Use a helper, such as strip.fill((0, 255, 0)).")

    def test_a_helper_with_the_wrong_values(self):
        for code, words in [
            ("strip.chase(GREEN)", "chase is missing a value: 'time'."),
            ("strip.fill[GREEN]", "Use round brackets here, not square ones."),
            ("strip.pulse()", "pulse is missing a value: 'color' and 'time'."),
            ("strip.fill(0, 255, 0)", "A color needs its own brackets, such as fill((0, 255, 0))."),
            ("strip.chase(GREEN, time, sped=3)", "chase doesn't use 'sped'. Did you mean 'speed'?"),
            ("strip.chase(GREEN, time, length=0, gap=0)", "length must be more than 0."),
            ("strip.chase(GREEN, time, length=-1)", "length must be more than 0."),
            ("strip.chase(GREEN, time, gap=-1)", "gap can't be less than 0."),
            ('strip.chase(GREEN, time, speed="fast")', "speed must be a number. This one is 'fast'."),
            ("strip.pulse(GREEN, time, seconds=0)", "seconds can't be 0."),
            ("strip.rainbow(time, seconds=0)", "seconds can't be 0."),
            ("strip.rainbow(time, brightness=50)", "brightness must be from 0 to 1."),
            ("strip.rainbow(time, brightness=-1)", "brightness must be from 0 to 1."),
            ("strip.rainbow(time, brightness='low')", "brightness must be a number."),
            ("strip.rainbow(GREEN)", "time must be a number. This one is (0, 255, 0)."),
        ]:
            self.expect_in_draw(code, words)

    def test_a_bad_color(self):
        for color in ["(0, 300, 0)", "(0, -1, 0)", "(0, 255)", "'green'", "5"]:
            words = f"A color is three numbers from 0 to 255, such as (0, 255, 0). This one is {color}."
            self.expect_in_draw(f"strip.fill({color})", words)

    def test_a_missing_or_wrong_draw_function(self):
        needs = "needs a function that starts like this: def draw(strip, alliance, time):"
        for source in ["GREEN = (0, 255, 0)\n", "draw = 5\n", "def drw(strip): pass\n"]:
            with self.subTest(source=source):
                message = self.message(source)

                self.assertIn("The LOW_BATTERY pattern has a mistake in low_battery.py.", message)
                self.assertIn(needs, message)

        self.expect("GREEN = 5\n\n\ndef draw(strip, time):\n    pass\n", 4, needs)

    def test_other_mistakes_that_python_finds(self):
        for code, words in [
            ("1 / 0", "This line divides by zero."),
            ("[1, 2][5]", "past the end"),
            ("{}['red']", "has nothing stored under 'red'"),
            ("import numpy", "Python can't find 'numpy'."),
            ("exit()", "This file can't stop Python."),
            ("GREEN += 1", "This line uses a name that has no value yet in this function."),
            ("draw(strip, alliance, time)", "A function keeps calling itself and never finishes."),
            ("for led in range(time): pass", "This needs a whole number. Use int(...) to make one."),
            ("strip.fill(GREEN * 0.5)", "You can't multiply a group of numbers, such as a color."),
            ("alliance.color = GREEN", "You can't change the alliance."),
            ("'a' + 5", "kind of value that doesn't work there"),
            ("int('five')", "Python says: ValueError: invalid literal for int()"),
        ]:
            self.expect_in_draw(code, words)

    def test_the_alliance_name_before_it_is_known(self):
        source = f"{DRAW}    alliance.name.upper()\n"
        write_season(self.folder, LAYOUT, {"AUTO": source})

        frame = Engine(load_season(self.folder)).draw("AUTO", None, connected=True, time=0.0)

        self.assertIn("alliance.name is None until the alliance is known.", frame.error)

    def test_a_mistake_that_cannot_be_put_into_words_still_shows_the_fallback(self):
        for name, source, line, words in [
            ("a key too long to print", f"{DRAW}    {{}}[10**5000]\n", 2, "KeyError"),
            ("odd names", f"globals()[5] = 5\n{DRAW}    strip.fill(GREN)\n", 3, "NameError"),
            (
                "an error without a message",
                f"class Odd(Exception):\n    __str__ = None\n\n\n{DRAW}    raise Odd\n",
                6,
                "Odd",
            ),
        ]:
            with self.subTest(name):
                self.expect(source, line, f"Python says: {words}")

    def test_the_line_is_the_students_own_line_closest_to_the_mistake(self):
        source = f"def dot(strip):\n    strip.fill(5)\n\n\n{DRAW}    dot(strip)\n"

        self.expect(source, 2, "A color is three numbers")

    def test_a_mode_without_a_pattern_file(self):
        write_season(self.folder, LAYOUT, {"AUTO": f"{DRAW}    pass\n"})
        (self.folder / "patterns" / "auto.py").unlink()

        frame = Engine(load_season(self.folder)).draw("AUTO", "red", connected=True, time=0.0)

        self.assertIn("The AUTO pattern has a mistake in auto.py.", frame.error)
        self.assertIn("Python can't find the file auto.py.", frame.error)

    def test_a_mistake_in_the_layout_or_the_mode_list_is_not_blamed_on_a_pattern(self):
        ring = {"name": "ring", "leds": 2}
        for file, source, place, words in [
            (
                "layout.py",
                f"LAYOUT = {[ring, ring]}",
                "The layout has a mistake in layout.py.",
                "Two sections are named 'ring'. Each section needs its own name.",
            ),
            (
                "layout.py",
                "LAYOUT = [\n    {'name': 'ring', 'leds': 2\n]\n",
                "The layout has a mistake on line 3 of layout.py.",
                "The brackets don't match, on this line or one above it.",
            ),
            (
                "layout.py",
                "LAYOUT = [{'leds': 2}]",
                "The layout has a mistake in layout.py.",
                "Section 1 needs a name in quotes.",
            ),
            (
                "layout.py",
                "LAYOUT = ['ring']",
                "The layout has a mistake in layout.py.",
                "Section 1 needs a name in quotes.",
            ),
            (
                "layout.py",
                "LAYOUT = [{'name': 'ring'}]",
                "The layout has a mistake in layout.py.",
                "The section 'ring' needs \"leds\", a whole number above 0.",
            ),
            (
                "layout.py",
                "LAYOUT = [{'name': 'ring', 'leds': 0}]",
                "The layout has a mistake in layout.py.",
                "The section 'ring' needs \"leds\", a whole number above 0.",
            ),
            (
                "layout.py",
                "layout = []",
                "The layout has a mistake in layout.py.",
                "This file needs a list named LAYOUT.",
            ),
            (
                "modes.py",
                "MODES = [AUTO]",
                "The mode list has a mistake on line 1 of modes.py.",
                "Use only plain numbers and text in quotes here.",
            ),
            (
                "modes.py",
                "MODES = ['AUTO', 5]",
                "The mode list has a mistake in modes.py.",
                "Each mode is a name in quotes. This one is 5.",
            ),
            (
                "layout.py",
                "LAYOUT = [\n    {'name': 'ring', 'leds': 4 * 4},\n]\n",
                "The layout has a mistake on line 2 of layout.py.",
                "Use only plain numbers and text in quotes here.",
            ),
            (
                "layout.py",
                "LAYOUT = [{'name': ring, 'leds': 2}]",
                "The layout has a mistake on line 1 of layout.py.",
                "Use only plain numbers and text in quotes here.",
            ),
            (
                "layout.py",
                "LAYOUT = [{[]: 2}]",
                "The layout has a mistake on line 1 of layout.py.",
                "Use only plain numbers and text in quotes here.",
            ),
            (
                "layout.py",
                "import os\nLAYOUT = [{'name': 'ring', 'leds': 2}]",
                "The layout has a mistake on line 1 of layout.py.",
                "This file can have only the list LAYOUT. Take this line out.",
            ),
            (
                "modes.py",
                "MODES = 'AUTO'",
                "The mode list has a mistake in modes.py.",
                "This file needs a list named MODES.",
            ),
        ]:
            with self.subTest(source=source):
                write_season(self.folder, [ring], {"AUTO": f"{DRAW}    pass\n"})
                (self.folder / file).write_text(source, encoding="utf-8")

                with self.assertRaises(Mistake) as caught:
                    load_season(self.folder)

                self.assertIn(place, str(caught.exception))
                self.assertIn(words, str(caught.exception))
                self.assertNotIn("draw", str(caught.exception))

    def test_a_mistake_in_a_settings_file_gets_no_advice_about_drawing(self):
        for source, words in [
            ("ROBOT_ADDRESS = AUTO", "Python doesn't know the name 'AUTO'. If it is text, put quotes"),
            ("exit()", "This file can't stop Python."),
            ("{}[10**5000]", "Python says: KeyError"),
            ("None.leds", "This is None, so it has no 'leds'.\n"),
            ("import numpy", "You can use only what the simulator's Python has."),
            ("time.sleep(1)", "Python doesn't know the name 'time'. If it is text, put quotes"),
        ]:
            with self.subTest(source=source):
                (self.folder / "settings.py").write_text(source, encoding="utf-8")

                with self.assertRaises(Mistake) as caught:
                    load_settings(self.folder)

                text = str(caught.exception)
                self.assertIn("The settings file has a mistake on line 1 of settings.py.", text)
                self.assertIn(words, text)
                self.assertNotIn("draw", text)

    def test_the_mode_list_is_read_and_never_run(self):
        # The LED Pi program reads it as root, and importing a pattern would run the pattern.
        made = self.folder / "made.txt"
        write_season(self.folder, LAYOUT, {"AUTO": f"{DRAW}    pass\n"})
        run = f"open({str(made)!r}, 'w')"
        for source in [
            "from season.patterns.auto import draw\nMODES = ['AUTO']\n",
            f"MODES = ['AUTO']\n{run}\n",
            f"MODES = ['AUTO', {run} and 'READY']\n",
        ]:
            with self.subTest(source=source):
                (self.folder / "modes.py").write_text(source, encoding="utf-8")

                with self.assertRaises(Mistake):
                    load_season(self.folder)

                self.assertFalse(made.exists())

    def test_the_layout_is_read_and_never_run(self):
        # The LED Pi program reads it as root, and a student lead can approve it.
        made = self.folder / "made.txt"
        write_season(self.folder, LAYOUT, {"AUTO": f"{DRAW}    pass\n"})
        layout = f"LAYOUT = {LAYOUT!r}\n"
        run = f"open({str(made)!r}, 'w')"
        for source in [
            f"{layout}{run}\n",
            f"LAYOUT = {run} and {LAYOUT!r}\n",
            f"LAYOUT = [{{'name': 'ring', 'leds': {run} and 2}}]\n",
            f"{layout}class Layout:\n    {run}\n",
            f"{layout}LAYOUT[{run}] = 5\n",
        ]:
            with self.subTest(source=source):
                (self.folder / "layout.py").write_text(source, encoding="utf-8")

                with self.assertRaises(Mistake):
                    load_season(self.folder)

                self.assertFalse(made.exists())

    def test_a_layout_can_have_comments_and_points_below_0(self):
        write_season(self.folder, LAYOUT, {"AUTO": f"{DRAW}    pass\n"})
        source = '"""The layout."""\n# Ours\nLAYOUT = [{"name": "a", "leds": 2, "start": (-1, +0.5)}]\n'
        (self.folder / "layout.py").write_text(source, encoding="utf-8")

        layout = load_season(self.folder).layout

        self.assertEqual(layout, [{"name": "a", "leds": 2, "start": (-1, 0.5)}])

    def test_a_pattern_that_would_never_draw(self):
        for source, words in [
            (f"{DRAW}    strip.fill((0, 9, 0))\n    yield\n", "Take yield out of it."),
            (f"async {DRAW}    strip.fill((0, 9, 0))\n", "Take out the word async."),
            (f"async {DRAW}    strip.fill((0, 9, 0))\n    yield\n", "Take out the word async."),
        ]:
            with self.subTest(source=source):
                self.assertIn("mistake on line 1 of low_battery.py", self.message(source))
                self.assertIn(words, self.message(source))

    def test_an_object_that_would_never_draw(self):
        call = "def __call__(self, strip, alliance, time):\n        strip.fill((0, 9, 0))\n"
        for source, words in [
            (f"class Painter:\n    {call}        yield\n", "Take yield out of it."),
            (f"class Painter:\n    async {call}", "Take out the word async."),
        ]:
            with self.subTest(source=source):
                message = self.message(f"{source}\n\ndraw = Painter()\n")
                self.assertIn("mistake on line 2 of low_battery.py", message)
                self.assertIn(words, message)


if __name__ == "__main__":
    unittest.main()
