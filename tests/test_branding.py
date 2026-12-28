"""Tests for the team's logo and colors on the simulator's page."""

import re
import unittest
from urllib.parse import urljoin

from playwright.sync_api import expect

from tests.simulator_page import SimulatorPageTest, read_color

# The least contrast that WCAG 2.2 AA allows.
FOR_TEXT = 4.5
FOR_CONTROLS = 3


def find_contrast(one, other):
    """Return the contrast of two colors, such as "rgb(0, 127, 0)", as WCAG counts it."""

    def find_light(color):
        parts = [part / 255 for part in read_color(color)]
        red, green, blue = [
            part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in parts
        ]
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    dark, light = sorted([find_light(one), find_light(other)])
    return (light + 0.05) / (dark + 0.05)


class BrandingTest(SimulatorPageTest):
    def style(self, element, name):
        """What the browser uses for this part of the element's style."""
        return element.evaluate("(element, name) => getComputedStyle(element)[name]", name)

    def expect_contrast(self, least, one, other):
        self.assertGreaterEqual(find_contrast(one, other), least, f"{one} on {other}")

    def test_the_header_has_the_logo_and_the_names(self):
        self.open_simulator()

        self.expect_logo()
        header = self.page.get_by_role("banner")
        expect(header.get_by_role("heading", level=1, name="LED simulator")).to_be_visible()
        expect(header.get_by_role("paragraph")).to_have_text(re.compile("."))  # The team.

    def test_the_icon_of_the_browser_tab_is_a_file_in_the_repo(self):
        self.open_simulator()
        icon = self.page.locator("link[rel=icon]").get_attribute("href")
        address = urljoin(self.page.url, icon)

        self.assertTrue(address.startswith(self.site), address)
        self.assertTrue(self.context.request.get(address).ok, address)

    def test_the_teams_colors_are_easy_to_see_in_light_and_dark_mode(self):
        self.open_simulator()
        body = self.page.locator("body")
        header = self.page.get_by_role("banner")
        link = self.page.locator("#github")
        warning = self.page.locator("#kept-copy-warning")
        warning.evaluate("warning => { warning.hidden = false; }")
        button = self.page.get_by_role("button", name="Download")
        button.focus()
        self.page.keyboard.press("Shift")  # So that the browser shows the focus.

        backgrounds = set()
        for scheme in ["light", "dark"]:
            with self.subTest(scheme=scheme):
                self.page.emulate_media(color_scheme=scheme)
                behind = self.style(body, "backgroundColor")
                in_header = self.style(header, "backgroundColor")
                backgrounds.add(behind)

                chosen, other = self.page.locator("#modes label").all()
                for text, back in [
                    (chosen, self.style(chosen, "backgroundColor")),
                    (other, self.style(other, "backgroundColor")),
                    (self.page.locator("#editor-note"), behind),
                    (link, behind),
                    (warning.get_by_role("link"), self.style(warning, "backgroundColor")),
                    (header.get_by_role("paragraph"), in_header),
                ]:
                    self.expect_contrast(FOR_TEXT, self.style(text, "color"), back)
                self.assertEqual(self.style(button, "outlineStyle"), "solid")
                line = self.style(header, "borderBottomColor")
                for control, back in [
                    (self.style(chosen, "backgroundColor"), self.style(other, "backgroundColor")),
                    (self.style(self.editor, "borderTopColor"), behind),
                    (line, in_header),
                    (line, behind),
                    (self.style(button, "borderTopColor"), behind),
                    (self.style(button, "outlineColor"), behind),
                    (self.style(self.page.get_by_role("radio", name="Red"), "accentColor"), behind),
                ]:
                    self.expect_contrast(FOR_CONTROLS, control, back)
        self.assertEqual(len(backgrounds), 2)


if __name__ == "__main__":
    unittest.main()
