"""Tests for what the engine shows when it can't show a mode's pattern."""

import tempfile
import unittest
from pathlib import Path

from engine import Engine, Season, load_season
from tests.seasons import write_season

REPO = Path(__file__).parents[1]
SECONDS = [step / 10 for step in range(100)]  # Ten seconds, ten times a second.


def is_white_pulse(frames):
    """True if the whole strip is one shade of white, and the shade changes."""
    whole = all(len(set(colors)) == 1 for colors in frames)
    white = all(red == green == blue for colors in frames for red, green, blue in colors)
    return whole and white and len({colors[0] for colors in frames}) > 1


class NoConnectionTest(unittest.TestCase):
    def setUp(self):
        self.engine = Engine(load_season(REPO / "season"))

    def frames(self, mode, alliance="red", connected=True):
        return [self.engine.draw(mode, alliance, connected, time).colors for time in SECONDS]

    def test_a_slow_white_pulse_shows_when_the_robot_is_disconnected(self):
        frames = self.frames("READY", connected=False)

        self.assertTrue(is_white_pulse(frames))
        shades = [colors[0][0] for colors in frames]
        self.assertGreater(min(shades), 0)
        peaks = [
            now
            for before, now, after in zip(shades, shades[1:], shades[2:])
            if before < now >= after
        ]
        self.assertIn(len(peaks), [2, 3])  # One every four seconds.

    def test_it_shows_before_the_first_mode_arrives(self):
        # Not assertEqual. It would take minutes to describe how so many colors differ.
        same = self.frames(None) == self.frames("READY", connected=False)
        self.assertTrue(same, "Something else shows before the first mode arrives.")

    def test_it_looks_different_from_every_mode(self):
        for mode in self.engine.season.modes:
            for alliance in ["red", "blue", None]:
                with self.subTest(mode=mode, alliance=alliance):
                    self.assertFalse(is_white_pulse(self.frames(mode, alliance)))


class UnknownModeTest(unittest.TestCase):
    def test_purple_and_yellow_blocks_show_for_a_mode_that_is_not_in_the_mode_list(self):
        engine = Engine(Season([], [{"name": "side", "leds": 12}], {}))

        for mode in ["NOT_IN_THE_LIST", "ready", ""]:
            with self.subTest(mode=mode):
                colors = engine.draw(mode, "red", connected=True, time=1.5).colors

                purple, yellow = (64, 0, 127), (127, 100, 0)
                self.assertEqual(colors, [purple] * 4 + [yellow] * 4 + [purple] * 4)


class SectionTestTest(unittest.TestCase):
    def test_every_section_has_its_own_color(self):
        for sections in [1, 4, 12]:
            with self.subTest(sections=sections):
                layout = [{"name": f"part {number}", "leds": 3} for number in range(sections)]
                engine = Engine(Season([], layout, {}))

                colors = engine.draw_section_test().colors

                self.assertEqual(len(colors), 3 * sections)
                shown = [set(colors[first : first + 3]) for first in range(0, len(colors), 3)]
                self.assertTrue(all(len(section) == 1 for section in shown))
                self.assertEqual(len(set.union(*shown)), sections)
                self.assertNotIn((0, 0, 0), colors)


class FallbackTest(unittest.TestCase):
    """Uses a small season with one good pattern and one that a test can break.

    The strip shows half of each number in a color, because of the brightness limit.
    """

    GOOD = "def draw(strip, alliance, time):\n    strip.fill((0, 18, 0))\n"

    def load(self, broken):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        layout = [{"name": "ring", "leds": 2}, {"name": "side", "leds": 3}]
        write_season(folder.name, layout, {"AUTO": self.GOOD, "TELEOP": broken})
        self.engine = Engine(load_season(folder.name))

    def draw(self, mode, alliance="red", connected=True, time=0.0):
        return self.engine.draw(mode, alliance, connected, time)

    def test_the_alliance_color_shows_in_place_of_a_pattern_that_crashes(self):
        start = "def draw(strip, alliance, time):\n    strip.fill((9, 9, 9))\n"
        for name, source in {
            "while it draws": start + "    oops",
            "while it loads": "oops\n" + start,
            "before Python can read it": start + "    strip.fill((9, 9, 9)",
            "by exiting": start + "    exit()",
            "by breaking a section": start + "    strip['ring']._colors = []",
            "because it has no draw": "GREEN = (0, 255, 0)",
        }.items():
            with self.subTest(crash=name):
                self.load(source)

                red, blue = (127, 0, 0), (0, 0, 127)
                self.assertEqual(self.draw("TELEOP", "red").colors, [red] * 5)
                self.assertEqual(self.draw("TELEOP", "blue").colors, [blue] * 5)
                self.assertEqual(self.draw("TELEOP", None).colors, [(32, 32, 32)] * 5)
                self.assertEqual(self.draw("AUTO").colors, [(0, 9, 0)] * 5)

    # Crashes only for the red alliance, so a test can tell if it was tried again.
    CRASHES_FOR_RED = """\
def draw(strip, alliance, time):
    if alliance.name == "red":
        oops
    strip.fill((0, 0, 18))
"""

    def test_a_crash_is_reported_once(self):
        self.load(self.CRASHES_FOR_RED)

        frames = [self.draw("TELEOP", time=time) for time in SECONDS]

        self.assertIn("oops", frames[0].error)
        self.assertEqual({frame.error for frame in frames[1:]}, {None})
        self.assertEqual({frame.fallback for frame in frames}, {True})

    def test_a_pattern_that_crashed_is_tried_again_only_when_the_mode_changes(self):
        red, blue, drawn = [(127, 0, 0)] * 5, [(0, 0, 127)] * 5, [(0, 0, 9)] * 5
        for name, other_mode in [("known", "AUTO"), ("unknown", "NOT_IN_THE_LIST")]:
            with self.subTest(other_mode=name):
                self.load(self.CRASHES_FOR_RED)
                self.assertEqual(self.draw("TELEOP", "red").colors, red)

                self.assertEqual(self.draw("TELEOP", "blue").colors, blue)
                self.draw("TELEOP", "blue", connected=False)
                self.draw(None, "blue")
                self.engine.draw_section_test()
                self.assertEqual(self.draw("TELEOP", "blue").colors, blue)

                self.draw(other_mode, "blue")
                frame = self.draw("TELEOP", "blue")
                self.assertEqual(frame.colors, drawn)
                self.assertFalse(frame.fallback)

    def test_the_fallback_shows_for_a_pattern_that_the_engine_was_told_to_give_up_on(self):
        self.load(self.GOOD)

        self.engine.give_up("TELEOP")

        frame = self.draw("TELEOP", "blue")
        self.assertEqual(frame.colors, [(0, 0, 127)] * 5)
        self.assertTrue(frame.fallback)
        self.assertIsNone(frame.error)
        self.draw("AUTO")
        self.assertEqual(self.draw("TELEOP").colors, [(0, 9, 0)] * 5)

    def test_a_pattern_file_does_not_run_until_its_mode_is_drawn(self):
        # So a file that never ends can't stop the other modes, or a pattern given up on.
        with tempfile.TemporaryDirectory() as folder:
            ran = Path(folder) / "ran"
            self.load(f"open({str(ran)!r}, 'w').close()\n{self.GOOD}")
            self.draw("AUTO")
            self.engine.give_up("TELEOP")
            self.draw("TELEOP")
            self.assertFalse(ran.exists())

            self.draw("AUTO")
            self.draw("TELEOP")
            self.assertTrue(ran.exists())

    def test_a_pattern_that_crashes_again_is_reported_again(self):
        for source in [self.CRASHES_FOR_RED, "oops"]:
            with self.subTest(source=source):
                self.load(source)
                first = self.draw("TELEOP").error
                self.draw("AUTO")

                again = self.draw("TELEOP")

                self.assertEqual(again.error, first)
                self.assertTrue(again.fallback)
                self.assertIsNone(self.draw("TELEOP").error)


if __name__ == "__main__":
    unittest.main()
