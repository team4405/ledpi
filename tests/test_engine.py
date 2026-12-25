"""Tests for the engine. It gets a season, mode, alliance, connection and time."""

import tempfile
import unittest
from pathlib import Path

from engine import Engine, Season, load_season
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

                    self.assertIsNone(frame.error)
                    self.assertEqual(len(frame.colors), leds)

    def test_the_same_mode_alliance_and_time_always_give_the_same_colors(self):
        def draw_all(engine, times):
            return {
                (mode, alliance, time): engine.draw(mode, alliance, True, time).colors
                for time in times
                for mode in engine.season.modes
                for alliance in ["red", "blue", None]
            }

        first = draw_all(Engine(load_season(REPO / "season")), [0.0, 0.7, 12.3])
        again = draw_all(Engine(load_season(REPO / "season")), [12.3, 0.7, 0.0])

        self.assertEqual(first, again)

    def test_every_pattern_runs_without_a_mistake_when_the_sections_are_longer(self):
        season = load_season(REPO / "season")
        layout = [{**section, "leds": section["leds"] + 7} for section in season.layout]
        engine = Engine(Season(season.modes, layout, season.patterns))

        for mode in season.modes:
            with self.subTest(mode=mode):
                frame = engine.draw(mode=mode, alliance="red", connected=True, time=1.5)

                self.assertIsNone(frame.error)  # How it looks is up to students.

    def test_each_mode_has_exactly_one_pattern(self):
        modes = load_season(REPO / "season").modes
        files = [path.stem.upper() for path in (REPO / "season" / "patterns").glob("*.py")]

        self.assertCountEqual(modes, files)


class PatternTest(unittest.TestCase):
    """Uses a small season written by the test, with sections of 2 and 3 LEDs.

    The strip shows half of each number in a color, because of the brightness limit.
    """

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.layout = [("ring", 2), ("side", 3)]

    def test_a_byte_order_mark_changes_nothing(self):
        # Some Windows editors start every file with this invisible character.
        layout = [{"name": "ring", "leds": 2}]
        source = "def draw(strip, alliance, time):\n    strip.fill((0, 255, 0))\n"
        write_season(self.folder, layout, {"AUTO": source})
        for path in Path(self.folder).rglob("*.py"):
            path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8-sig")

        season = load_season(self.folder)
        frame = Engine(season).draw("AUTO", "red", connected=True, time=0.0)

        self.assertEqual((season.modes, season.layout), (["AUTO"], layout))
        self.assertIsNone(frame.error)
        self.assertEqual(frame.colors, [(0, 127, 0)] * 2)

    def draw_frame(self, *lines, alliance="red", time=0.0):
        """Return the frame for a pattern with these lines in its draw function."""
        layout = [{"name": name, "leds": leds} for name, leds in self.layout]
        body = "".join(f"    {line}\n" for line in lines)
        source = "def draw(strip, alliance, time):\n" + body
        write_season(self.folder, layout, {"AUTO": source})
        engine = Engine(load_season(self.folder))
        return engine.draw(mode="AUTO", alliance=alliance, connected=True, time=time)

    def draw(self, *lines, **settings):
        """Return only the colors. The pattern must have no mistake."""
        frame = self.draw_frame(*lines, **settings)
        self.assertIsNone(frame.error)
        return frame.colors

    def test_a_pattern_draws_only_on_the_section_it_names(self):
        colors = self.draw('strip["side"].fill((2, 4, 6))')

        self.assertEqual(colors, [(0, 0, 0)] * 2 + [(1, 2, 3)] * 3)

    def test_a_section_can_change_length_without_changing_the_pattern(self):
        lines = ["strip.fill((2, 2, 2))", 'strip["ring"].fill((18, 18, 18))']
        for ring, side in [(2, 3), (4, 1)]:
            with self.subTest(ring=ring, side=side):
                self.layout = [("ring", ring), ("side", side)]

                self.assertEqual(self.draw(*lines), [(9, 9, 9)] * ring + [(1, 1, 1)] * side)

    def test_every_helper_reaches_every_led_at_any_length(self):
        dark = (0, 0, 0)
        for helper in [
            "fill((9, 0, 0))",
            "chase((9, 0, 0), time, speed=1, length=1, gap=3)",
            "pulse((9, 0, 0), time)",
            "rainbow(time)",
        ]:
            for leds in [1, 3, 50]:
                with self.subTest(helper=helper, leds=leds):
                    self.layout = [("ring", 2), ("side", leds)]
                    frames = [
                        self.draw(f'strip["side"].{helper}', time=time)
                        for time in (0.0, 1.0, 2.0, 3.0)
                    ]

                    lit = [any(color != dark for color in led) for led in zip(*frames)]
                    self.assertEqual(lit, [False] * 2 + [True] * leds)

    def test_a_pattern_knows_the_alliance_and_the_time(self):
        lines = [
            'blue = 200 if alliance.name == "blue" else 0',
            'strip["ring"].fill((int(time) * 2, 0, blue))',
        ]

        self.assertEqual(self.draw(*lines, alliance="blue", time=7.0)[0], (7, 0, 100))
        self.assertEqual(self.draw(*lines, alliance=None, time=9.0)[0], (9, 0, 0))

    def test_a_pattern_can_fill_the_whole_strip_with_the_alliance_color(self):
        for alliance, color in [("red", (127, 0, 0)), ("blue", (0, 0, 127))]:
            with self.subTest(alliance=alliance):
                colors = self.draw("strip.fill(alliance.color)", alliance=alliance)

                self.assertEqual(colors, [color] * 5)

    def test_an_unknown_alliance_gives_a_dim_white(self):
        colors = self.draw("strip.fill(alliance.color)", alliance=None)

        red, green, blue = colors[0]
        self.assertTrue(red == green == blue)
        self.assertTrue(0 < red < 64)

    def test_a_chase_moves_groups_of_lit_leds_along(self):
        self.layout = [("ring", 1), ("side", 8)]
        lit, dark = (9, 0, 0), (0, 0, 0)
        line = 'strip["side"].chase((18, 0, 0), time, speed=2, length=1, gap=3)'

        self.assertEqual(self.draw(line, time=0.0), [dark] + [lit, dark, dark, dark] * 2)
        self.assertEqual(self.draw(line, time=0.5), [dark] + [dark, lit, dark, dark] * 2)
        self.assertEqual(self.draw(line, time=1.0), [dark] + [dark, dark, lit, dark] * 2)

    def test_a_chase_on_the_whole_strip_runs_from_one_section_into_the_next(self):
        lit, dark = (9, 0, 0), (0, 0, 0)
        line = "strip.chase((18, 0, 0), time, speed=1, length=2, gap=2)"

        self.assertEqual(self.draw(line, time=1.0), [dark, lit, lit, dark, dark])

    def test_a_chase_with_a_speed_below_zero_runs_the_other_way(self):
        lit, dark = (9, 0, 0), (0, 0, 0)
        line = "strip.chase((18, 0, 0), time, speed=-1, length=2, gap=2)"

        self.assertEqual(self.draw(line, time=1.0), [lit, dark, dark, lit, lit])

    def test_a_pulse_fades_down_and_back_up_without_going_dark(self):
        line = 'strip["ring"].pulse((200, 100, 0), time, seconds=4)'
        brightness = [self.draw(line, time=time)[0] for time in (0.0, 1.0, 2.0, 3.0, 4.0)]

        full, middle, dim = (100, 50, 0), (55, 27, 0), (10, 5, 0)
        self.assertEqual(brightness, [full, middle, dim, middle, full])

    def test_a_rainbow_spreads_every_hue_out_and_moves_along(self):
        red, green, blue = (127, 0, 0), (0, 127, 0), (0, 0, 127)
        line = 'strip["side"].rainbow(time, seconds=6)'

        self.assertEqual(self.draw(line, time=0.0)[2:], [red, green, blue])
        pink, lime, sky = (127, 0, 76), (76, 127, 0), (0, 76, 127)
        self.assertEqual(self.draw(line, time=0.6)[2:], [pink, lime, sky])
        self.assertEqual(self.draw(line, time=2.0)[2:], [blue, red, green])
        self.assertEqual(self.draw(line, time=6.0)[2:], [red, green, blue])

    def test_a_rainbow_can_be_darker(self):
        line = 'strip["side"].rainbow(time, brightness=0.6)'

        self.assertEqual(self.draw(line)[2:], [(76, 0, 0), (0, 76, 0), (0, 0, 76)])

    def test_a_changed_pattern_file_is_used_the_next_time_it_loads(self):
        self.draw('strip["ring"].fill((2, 2, 2))')

        self.assertEqual(self.draw('strip["ring"].fill((4, 4, 4))')[0], (2, 2, 2))

    def test_a_color_with_fractions_is_rounded(self):
        self.assertEqual(self.draw('strip["ring"].fill((0, 127.6, 0.2))')[0], (0, 64, 0))

    def test_a_pattern_cannot_skip_the_color_check(self):
        for line in [
            'strip["ring"].colors = (0, 255, 0)',
            'strip["ring"].colors[0] = (300, 0, 0)',
            'strip["ring"]._colors[0] = (300, 0, 0)',
            "strip.colors[0] = (300, 0, 0)",
        ]:
            with self.subTest(line=line):
                frame = self.draw_frame(line)

                self.assertIsNotNone(frame.error)
                self.assertEqual(frame.colors, [(127, 0, 0)] * 5)


if __name__ == "__main__":
    unittest.main()
