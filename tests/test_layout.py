"""Tests for where things are on the simulator's page, and for its high contrast mode."""

import unittest

from playwright.sync_api import expect

from tests.simulator_page import BLUE, GREEN, LAYOUT, REPO, START_TIMEOUT, SimulatorPageTest

LAPTOP = {"width": 1280, "height": 800}
TWO_COLORS = """\
def draw(strip, alliance, time):
    strip["ring"].fill((0, 255, 0))
    strip["side"].fill((0, 0, 255))
"""


def find_end(box):
    return box["y"] + box["height"]


class LayoutTest(SimulatorPageTest):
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
                # The whole drawing is inside its dark background.
                for led in self.page.locator(".led").all():
                    box = led.bounding_box()
                    self.assertGreaterEqual(box["x"], strip["x"])
                    self.assertGreaterEqual(box["y"], strip["y"])
                    self.assertLessEqual(box["x"] + box["width"], strip["x"] + strip["width"])
                    self.assertLessEqual(find_end(box), find_end(strip))

    def test_a_strip_of_any_shape_fits_in_the_drawing(self):
        self.page.set_viewport_size(LAPTOP)
        for name, end in [("wide", (400, 0)), ("tall", (0, 400))]:
            with self.subTest(shape=name):
                self.open_simulator(layout=[
                    {"name": "ring", "leds": 3, "center": (0, 0), "radius": 5},
                    {"name": "side", "leds": 5, "start": (0, 0), "end": end},
                ])
                around = self.page.locator(".robot").bounding_box()
                for led in self.page.locator(".led").all():
                    box = led.bounding_box()
                    self.assertGreaterEqual(box["x"], around["x"])
                    self.assertGreaterEqual(box["y"], around["y"])
                    self.assertLessEqual(box["x"] + box["width"], around["x"] + around["width"])
                    self.assertLessEqual(find_end(box), find_end(around))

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

    def test_the_brightness_note_shows_without_opening_anything(self):
        self.open_simulator()

        expect(self.page.get_by_text("No LED goes over 50% brightness.")).to_be_visible()

    def test_the_glossary_has_two_groups_with_names(self):
        self.open_simulator()
        glossary = self.page.get_by_role("region", name="What you can use in a pattern")

        for title, first, last in [
            ("Strip helpers", "fill", "rainbow"),
            ("Parts of a pattern", "strip", "Colors"),
        ]:
            with self.subTest(group=title):
                heading = self.page.get_by_role("heading", name=title, exact=True)
                group = glossary.locator(".rows > div").filter(has=heading)
                names = group.locator("summary > :first-child").all_inner_texts()
                self.assertEqual([names[0], names[-1]], [first, last])


class HighContrastTest(SimulatorPageTest):
    """The browser then uses the student's own few colors, for everything except the strip."""

    def open_with_forced_colors(self, scheme):
        self.page.emulate_media(forced_colors="active", color_scheme=scheme)
        self.open_simulator(TWO_COLORS)

    def test_the_strip_keeps_its_colors_and_the_rest_of_the_page_does_not(self):
        for scheme, page_color in [("light", "rgb(255, 255, 255)"), ("dark", "rgb(0, 0, 0)")]:
            with self.subTest(scheme=scheme):
                self.open_with_forced_colors(scheme)

                self.expect_strip([GREEN] * 3 + [BLUE] * 5)
                for name in self.page.locator(".name").all():
                    expect(name).to_have_css("color", "rgb(236, 236, 240)")
                expect(self.page.locator(".robot")).to_have_css(
                    "background-color", "rgb(16, 16, 20)"
                )
                expect(self.page.locator("body")).to_have_css("background-color", page_color)

    def test_the_chosen_mode_has_a_radio_button_that_shows(self):
        # The backgrounds that show it in other modes are gone.
        self.open_with_forced_colors("dark")

        for mode in ["AIMING", "TELEOP"]:
            radio = self.page.get_by_role("radio", name=mode)
            expect(radio).to_have_css("opacity", "1")
            expect(radio).to_have_css("position", "static")
            self.assertGreater(radio.bounding_box()["width"], 10)


if __name__ == "__main__":
    unittest.main()
