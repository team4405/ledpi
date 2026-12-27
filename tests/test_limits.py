"""Tests for the brightness and current limits. Every frame has to stay inside both."""

import tempfile
import unittest
from pathlib import Path

from engine import Engine, Mistake, Season, limits, load_season
from engine.dimming import is_inside_limits
from engine.strip import Strip
from tests.seasons import write_season

REPO = Path(__file__).parents[1]


class LimitsTest(unittest.TestCase):
    """Uses a season written by the test, so each strip can be as long as the test needs."""

    def load(self, source, leds, ring=1):
        """Return an engine for a strip with this many LEDs. The last ones are its ring."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        layout = [{"name": "side", "leds": leds - ring}, {"name": "ring", "leds": ring}]
        write_season(folder.name, layout, {"AUTO": source})
        return Engine(load_season(folder.name))

    def draw(self, *lines, leds, ring=1):
        """Return the frame for a pattern with these lines in its draw function."""
        body = "".join(f"    {line}\n" for line in lines)
        engine = self.load("def draw(strip, alliance, time):\n" + body, leds, ring)
        frame = engine.draw("AUTO", "red", connected=True, time=0.0)
        self.assertIsNone(frame.error)
        return frame

    def test_no_led_is_brighter_than_half(self):
        for asked, shown in [
            ((255, 255, 255), (127, 127, 127)),
            ((0, 255, 0), (0, 127, 0)),
            ((254, 100, 11), (127, 50, 5)),
            ((1, 0, 0), (0, 0, 0)),
        ]:
            with self.subTest(asked=asked):
                self.assertEqual(self.draw(f"strip.fill({asked})", leds=3).colors, [shown] * 3)

    def test_the_estimate_counts_every_led_and_every_color(self):
        # 1 mA for each LED, and 20 mA for each color at full brightness. Half
        # brightness is 127 of 255, so one color adds 9.96 mA.
        for asked, amps in [
            ("(0, 0, 0)", 0.100),
            ("(255, 0, 0)", 1.096),
            ("(0, 0, 255)", 1.096),
            ("(100, 100, 50)", 1.080),
        ]:
            with self.subTest(asked=asked):
                frame = self.draw(f"strip.fill({asked})", leds=100)

                self.assertAlmostEqual(frame.amps, amps, places=3)

    def test_the_led_pi_refuses_a_frame_that_is_over_the_current_limit(self):
        # With 80 LEDs, (102, 102, 102) needs exactly 2 A. No LED here is too bright.
        frame = [[102, 102, 102] for led in range(80)]
        self.assertTrue(is_inside_limits(frame, 80))

        frame[-1] = [102, 103, 102]
        self.assertFalse(is_inside_limits(frame, 80))

    def test_a_frame_is_dimmed_only_when_it_goes_over_the_current_limit(self):
        # With 80 LEDs, (102, 102, 102) needs exactly 2 A.
        for name, asked, shown, dimmed in [
            ("under", (202, 204, 204), (101, 102, 102), False),
            ("at", (204, 204, 204), (102, 102, 102), False),
            ("over", (206, 204, 204), (102, 101, 101), True),
        ]:
            with self.subTest(limit=name):
                frame = self.draw(f"strip.fill({asked})", leds=80)

                self.assertEqual(frame.colors, [shown] * 80)
                self.assertLessEqual(frame.amps, 2)
                self.assertEqual(frame.dimmed, dimmed)
                self.assertEqual(frame.needed_amps > 2, dimmed)

    def test_all_white_is_dimmed_to_the_current_limit(self):
        frame = self.draw("strip.fill((255, 255, 255))", leds=126)

        self.assertEqual(frame.colors, [(63, 63, 63)] * 126)
        self.assertAlmostEqual(frame.needed_amps, 3.891, places=3)
        self.assertAlmostEqual(frame.amps, 1.994, places=3)

    def test_dimming_keeps_the_colors_in_proportion_on_the_whole_strip(self):
        frame = self.draw(
            "strip.fill((240, 120, 60))", 'strip["ring"].fill((0, 60, 0))', leds=400, ring=100
        )

        self.assertTrue(frame.dimmed)
        self.assertEqual(frame.colors[0], (37, 18, 9))
        self.assertEqual(frame.colors[-1], (0, 9, 0))

    def test_the_limits_apply_to_the_built_in_patterns_and_the_fallback(self):
        engine = self.load("oops", leds=400, ring=100)
        times = [step / 4 for step in range(20)]
        for name, frames in {
            "no connection": [engine.draw(None, "red", False, time) for time in times],
            "unknown mode": [engine.draw("NOT_IN_THE_LIST", "red", True, 0.0)],
            "section test": [engine.draw_section_test()],
            "fallback": [engine.draw("AUTO", "red", True, 0.0)],
        }.items():
            with self.subTest(pattern=name):
                self.assertTrue(any(frame.dimmed for frame in frames))
                self.assert_inside_the_limits(frames)

    def test_the_limits_apply_to_every_mode_in_the_real_season(self):
        engine = Engine(load_season(REPO / "season"))
        times = [step / 10 for step in range(100)]
        for mode in engine.season.modes:
            for alliance in ["red", "blue", None]:
                with self.subTest(mode=mode, alliance=alliance):
                    self.assert_inside_the_limits(
                        [engine.draw(mode, alliance, True, time) for time in times]
                    )

    def assert_inside_the_limits(self, frames):
        brightest = max(max(color) for frame in frames for color in frame.colors)
        self.assertLessEqual(brightest, 127)
        self.assertLessEqual(max(frame.amps for frame in frames), 2)

    def test_a_pattern_cannot_change_the_limits(self):
        for name in ["MAX_BRIGHTNESS", "MAX_AMPS"]:
            self.addCleanup(setattr, limits, name, getattr(limits, name))

        for limit, asked, shown in [
            ("MAX_BRIGHTNESS = 1", (255, 0, 0), (127, 0, 0)),
            ("MAX_AMPS = 100", (255, 255, 255), (63, 63, 63)),
        ]:
            with self.subTest(limit=limit):
                frame = self.draw(
                    "from engine import limits",
                    f"limits.{limit}",
                    f"strip.fill({asked})",
                    leds=126,
                )

                self.assertEqual(frame.colors, [shown] * 126)

    def test_a_strip_keeps_its_length_when_the_layout_changes(self):
        for name, change in [
            ("a new section", lambda layout: layout.append({"name": "more", "leds": 5000})),
            ("a longer section", lambda layout: layout[0].update(leds=5000)),
        ]:
            with self.subTest(change=name):
                layout = [{"name": "side", "leds": 125}, {"name": "ring", "leds": 1}]
                strip = Strip(layout)

                change(layout)

                strip.fill((255, 0, 0))
                self.assertEqual(len(strip), 126)
                self.assertEqual(strip.colors, ((255, 0, 0),) * 126)

    def test_a_strip_that_is_over_the_current_limit_when_dark_stays_dark(self):
        # Loading a layout this long is a mistake, so this season skips that check.
        engine = Engine(Season([], [{"name": "side", "leds": 2500}], {}))

        frame = engine.draw_section_test()

        # Comparing two long lists is very slow when they are different.
        self.assertEqual(len(frame.colors), 2500)
        self.assertEqual(set(frame.colors), {(0, 0, 0)})

    def test_a_layout_that_is_over_the_current_limit_when_dark_is_a_mistake(self):
        self.assertLessEqual(self.draw("strip.fill((9, 9, 9))", leds=2000).amps, 2)

        with self.assertRaises(Mistake) as caught:
            self.draw("strip.fill((9, 9, 9))", leds=2001)

        self.assertIn("The strip has 2001 LEDs. The limit is 2000.", str(caught.exception))


class SampleSeasonTest(unittest.TestCase):
    """The simulator opens on DISABLED, so the sample pattern should not start with a warning."""

    def test_the_sample_disabled_pattern_is_never_dimmed(self):
        engine = Engine(load_season(REPO / "season"))
        times = [step / 50 for step in range(30 * 50)]  # Three trips of its rainbow.
        for alliance in ["red", "blue", None]:
            with self.subTest(alliance=alliance):
                frames = [engine.draw("DISABLED", alliance, True, time) for time in times]

                highest = max(frames, key=lambda frame: frame.needed_amps)
                self.assertFalse(
                    highest.dimmed,
                    f"The DISABLED pattern needs {highest.needed_amps:.3f} A. That is over the "
                    "current limit, so the strip is dimmed. In season/patterns/disabled.py, "
                    "use darker colors, light fewer LEDs, or give rainbow a lower brightness.",
                )


if __name__ == "__main__":
    unittest.main()
