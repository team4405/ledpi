"""Tests for the engine. It gets a season, mode, alliance, connection and time."""

import tempfile
import unittest
from pathlib import Path

from engine import Engine, load_season
from tests.seasons import write_season

REPO = Path(__file__).parents[1]


class RealSeasonTest(unittest.TestCase):
    """Checks the season in this repo, whatever its patterns look like."""

    def test_every_mode_draws_the_whole_strip(self):
        season = load_season(REPO / "season")
        engine = Engine(season)
        leds = sum(section["leds"] for section in season.layout)

        for mode in season.modes:
            for alliance in ["red", "blue", None]:
                with self.subTest(mode=mode, alliance=alliance):
                    frame = engine.draw(mode=mode, alliance=alliance, connected=True, time=1.5)

                    self.assertEqual(len(frame.colors), leds)


class PatternTest(unittest.TestCase):
    """Uses a small season written by the test, with sections of 2 and 3 LEDs."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.layout = [("ring", 2), ("side", 3)]

    def draw_source(self, source, alliance="red", connected=True, time=0.0):
        """Return the colors the engine gives for a pattern file with this source."""
        write_season(self.folder, self.layout, {"AUTO": source})
        engine = Engine(load_season(self.folder))
        frame = engine.draw(mode="AUTO", alliance=alliance, connected=connected, time=time)
        return frame.colors

    def draw(self, *lines, **settings):
        """Do the same for a pattern with these lines in its draw function."""
        body = "".join(f"    {line}\n" for line in lines)
        return self.draw_source("def draw(strip, alliance, time):\n" + body, **settings)

    def test_a_pattern_draws_only_on_the_section_it_names(self):
        colors = self.draw('strip["side"].fill((1, 2, 3))')

        self.assertEqual(colors, [(0, 0, 0)] * 2 + [(1, 2, 3)] * 3)

    def test_a_pattern_knows_the_alliance_and_the_time(self):
        lines = [
            'blue = 200 if alliance == "blue" else 0',
            'strip["ring"].fill((int(time), 0, blue))',
        ]

        self.assertEqual(self.draw(*lines, alliance="blue", time=7.0)[0], (7, 0, 200))
        self.assertEqual(self.draw(*lines, alliance=None, time=9.0)[0], (9, 0, 0))

    def test_a_changed_pattern_file_is_used_the_next_time_it_loads(self):
        self.draw('strip["ring"].fill((1, 1, 1))')

        self.assertEqual(self.draw('strip["ring"].fill((2, 2, 2))')[0], (2, 2, 2))

    def test_the_strip_is_dark_while_the_robot_is_disconnected(self):
        colors = self.draw('strip["ring"].fill((9, 9, 9))', connected=False)

        self.assertEqual(colors, [(0, 0, 0)] * 5)

    def test_a_color_that_cannot_be_shown_is_a_clear_mistake(self):
        for color in ["(0, 300, 0)", "(0, -1, 0)", "(0, 255)", '"green"', "5"]:
            with self.subTest(color=color):
                with self.assertRaisesRegex(ValueError, "three numbers from 0 to 255"):
                    self.draw(f'strip["ring"].fill({color})')

    def test_a_color_with_fractions_is_rounded(self):
        self.assertEqual(self.draw('strip["ring"].fill((0, 127.6, 0.2))')[0], (0, 128, 0))

    def test_a_pattern_cannot_skip_the_color_check(self):
        for line in [
            'strip["ring"].colors = (0, 255, 0)',
            'strip["ring"].colors[0] = (300, 0, 0)',
            'strip["ring"]._colors[0] = (300, 0, 0)',
            "strip.colors[0] = (300, 0, 0)",
        ]:
            with self.subTest(line=line):
                with self.assertRaises((AttributeError, TypeError, ValueError)):
                    self.draw(line)

    def test_a_section_with_the_wrong_number_of_colors_is_a_clear_mistake(self):
        # Only a pattern that reaches inside a section can do this.
        with self.assertRaisesRegex(ValueError, "'ring' has 2 LEDs, but got 4 colors"):
            self.draw('strip["ring"]._colors = [(0, 255, 0)] * 4')

    def test_two_sections_with_the_same_name_are_a_clear_mistake(self):
        self.layout = [("side", 2), ("side", 3)]

        with self.assertRaisesRegex(ValueError, "more than one section named 'side'"):
            self.draw("pass")

    def test_a_pattern_file_without_draw_is_a_clear_mistake(self):
        with self.assertRaisesRegex(ValueError, "auto.py needs a function named draw"):
            self.draw_source("COLOR = (0, 255, 0)")


if __name__ == "__main__":
    unittest.main()
