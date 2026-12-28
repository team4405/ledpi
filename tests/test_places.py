"""Tests for where things are on the simulator's page, and for its high contrast mode."""

import unittest
from itertools import combinations

from playwright.sync_api import expect

from tests.seasons import write_season
from tests.simulator_page import BLUE, GREEN, LAYOUT, REPO, START_TIMEOUT, SimulatorPageTest

LAPTOP = {"width": 1280, "height": 800}
PLAIN = """\
def draw(strip, alliance, time):
    strip.fill((0, 255, 0))
"""
TWO_COLORS = """\
def draw(strip, alliance, time):
    strip["ring"].fill((0, 255, 0))
    strip["side"].fill((0, 0, 255))
"""


def find_end(box):
    return box["y"] + box["height"]


class PlacesTest(SimulatorPageTest):
    def test_the_strip_and_the_editor_fit_on_the_first_screen_of_a_laptop(self):
        for height in [650, 800, 1200]:
            with self.subTest(height=height):
                self.page.set_viewport_size({**LAPTOP, "height": height})
                self.open_page(REPO / "season")
                editor = self.page.get_by_role("textbox")
                expect(editor).to_be_enabled(timeout=START_TIMEOUT)

                strip, editor = self.page.locator(".robot").bounding_box(), editor.bounding_box()

                self.assertAlmostEqual(strip["y"], editor["y"], delta=1)
                self.assertAlmostEqual(strip["height"], editor["height"], delta=1)
                self.assertLess(strip["x"] + strip["width"], editor["x"])
                self.assertLessEqual(find_end(editor), height)
                self.expect_drawing_fits()

    def expect_drawing_fits(self):
        """Check that the LEDs and names are inside the dark area, and no name is over another."""
        around = self.page.locator(".robot").bounding_box()
        names = [
            name.evaluate(  # Only the text. The space around it can be over something else.
                """name => {
                    const range = document.createRange();
                    range.selectNodeContents(name);
                    const { x, y, width, height } = range.getBoundingClientRect();
                    return { x, y, width, height };
                }"""
            )
            for name in self.page.locator(".name").all()
        ]
        for box in [*names, *(led.bounding_box() for led in self.page.locator(".led").all())]:
            self.assertGreaterEqual(box["x"], around["x"])
            self.assertGreaterEqual(box["y"], around["y"])
            self.assertLessEqual(box["x"] + box["width"], around["x"] + around["width"])
            self.assertLessEqual(find_end(box), find_end(around))
        for one, other in combinations(names, 2):
            beside = (
                one["x"] + one["width"] <= other["x"] or other["x"] + other["width"] <= one["x"]
            )
            self.assertTrue(beside or find_end(one) <= other["y"] or find_end(other) <= one["y"])

    def test_a_strip_of_any_shape_fits_in_the_drawing(self):
        ring = {"name": "ring", "leds": 3, "center": (0, 0), "radius": 5}
        flat = {"name": "bumper", "leds": 5, "start": (0, 0), "end": (400, 0)}
        tall = {"name": "side", "leds": 5, "start": (0, 0), "end": (0, 400)}
        front_left = {"name": "front_left", "leds": 5, "start": (0, 0), "end": (0, 50)}
        front_right = {"name": "front_right", "leds": 5, "start": (30, 0), "end": (30, 50)}
        for size in [{**LAPTOP, "height": 650}, {"width": 320, "height": 640}]:
            self.page.set_viewport_size(size)
            for layout in [[ring, flat], [ring, tall], [flat], [tall], [front_left, front_right]]:
                with self.subTest(size=size, layout=[section["name"] for section in layout]):
                    self.open_simulator(PLAIN, layout)

                    self.expect_drawing_fits()

    def test_large_text_fits_on_a_phone(self):
        self.page.set_viewport_size({"width": 320, "height": 640})
        self.open_simulator()

        self.page.evaluate("document.documentElement.style.fontSize = '200%'")

        for label in self.page.locator("fieldset label").all():
            box = label.bounding_box()
            self.assertLessEqual(box["x"] + box["width"], 320, label.inner_text())
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)

    def test_the_names_of_the_choices_stay_beside_them_with_wide_letters(self):
        self.page.set_viewport_size(LAPTOP)
        self.open_simulator()
        self.page.add_style_tag(  # The spacing that WCAG 2.2 has to leave room for.
            content="* { font-family: Verdana, sans-serif; letter-spacing: 0.12em !important; }"
        )

        for group in self.page.locator("fieldset").all():
            name = group.locator("legend").bounding_box()
            first = group.locator("label").first.bounding_box()
            self.assertLessEqual(name["x"] + name["width"], first["x"])

    def test_a_very_long_mode_name_fits_on_a_phone(self):
        season = self.new_folder()
        write_season(season, LAYOUT, {"AUTONOMOUS_LEFT_SIDE_SCORING": PLAIN})
        self.page.set_viewport_size({"width": 320, "height": 640})
        self.open_page(season)
        expect(self.page.get_by_role("textbox")).to_be_enabled(timeout=START_TIMEOUT)

        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)

    def test_a_message_about_the_pattern_shows_right_under_the_editor(self):
        # Long enough to go over the current limit.
        layout = [LAYOUT[0], {**LAYOUT[1], "leds": 120}]
        for size in [LAPTOP, {"width": 390, "height": 844}]:
            self.page.set_viewport_size(size)
            for new, message, words in [
                ("(0, 255, 0", self.mistake, "A bracket on this line is never closed."),
                ("(255, 255, 255)", self.limit_message, "The limit is 2 A."),
            ]:
                with self.subTest(size=size, words=words):
                    self.open_simulator(layout=layout)
                    controls = self.page.locator("fieldset").all()
                    still = [self.editor, self.page.locator(".robot"), *controls]
                    before = [self.find_place(part) for part in still]

                    self.edit("(0, 255, 0)", new)

                    expect(message).to_contain_text(words)
                    self.assertEqual([self.find_place(part) for part in still], before)
                    space = self.find_place(message)["y"] - find_end(before[0])
                    self.assertGreaterEqual(space, 0)
                    self.assertLess(space, 24)


class HighContrastTest(SimulatorPageTest):
    """The browser then uses the student's own few colors, for everything except the strip."""

    def read_style(self, selector, name):
        return self.page.locator(selector).first.evaluate(
            "(element, name) => getComputedStyle(element)[name]", name
        )

    def test_the_strip_keeps_its_colors_and_the_rest_of_the_page_does_not(self):
        self.open_simulator(TWO_COLORS)
        for scheme, page_color in [("light", "rgb(255, 255, 255)"), ("dark", "rgb(0, 0, 0)")]:
            with self.subTest(scheme=scheme):
                in_drawing = [(".name", "color"), (".robot", "backgroundColor")]
                self.page.emulate_media(forced_colors="none", color_scheme=scheme)
                normal = [self.read_style(*style) for style in in_drawing]

                self.page.emulate_media(forced_colors="active", color_scheme=scheme)

                self.expect_strip([GREEN] * 3 + [BLUE] * 5)
                self.assertEqual([self.read_style(*style) for style in in_drawing], normal)
                self.assertEqual(self.read_style("body", "backgroundColor"), page_color)

    def test_the_chosen_mode_has_a_radio_button_that_shows(self):
        # The backgrounds that show it in other modes are gone.
        self.page.emulate_media(forced_colors="active", color_scheme="dark")
        self.open_simulator()

        for label in self.page.locator("#modes label").all():
            radio = label.get_by_role("radio")
            expect(radio).to_have_css("opacity", "1")
            self.assertGreater(radio.bounding_box()["width"], 10)
            # It is beside the name, and not over it.
            self.assertLess(radio.bounding_box()["width"], label.bounding_box()["width"] / 3)


if __name__ == "__main__":
    unittest.main()
