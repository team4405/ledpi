"""Tests for the help on the simulator's page. They open and close it in a real browser."""

import re
import unittest

from playwright.sync_api import expect

from engine.limits import MAX_AMPS, MAX_FLASHES_PER_SECOND
from tests.simulator_page import REPO, START_TIMEOUT, SimulatorPageTest
from tests.test_guides import find_places
from tests.test_simulator import LONG_LAYOUT

# Each part of the help, and the sentence that always shows above it.
HELP = {
    "Getting started": "Pick a mode, change its pattern and watch the strip.",
    "Alliance and Show": "Use Alliance and Show to see what else the strip can show.",
    "Current and flashing": "The limits on current and flashing keep people and hardware safe.",
    "Drafts and handing in": "Your team gets your pattern only after you hand it in.",
}

# The names of the glossary's rows. tests/test_glossary.py is about what is in them.
GLOSSARY = ["fill", "chase", "pulse", "rainbow", "strip", "alliance", "time", "Colors"]
ALL_TITLES = [*HELP, *GLOSSARY]


class HelpTest(SimulatorPageTest):
    def help(self, title):
        """The part of the page that opens and closes under this title."""
        title = re.compile(f"^{title}(:|$)")  # A row says more after a colon.
        return self.page.locator("details", has=self.page.locator("summary", has_text=title))

    def open_help(self, title):
        """Open the help with this title, and return it."""
        found = self.help(title)
        found.locator("summary").click(timeout=5000)
        return found

    def expect_all_closed(self):
        expect(self.page.locator("details[open]")).to_have_count(0)
        for title, sentence in HELP.items():
            with self.subTest(title=title):
                expect(self.page.get_by_text(sentence)).to_be_visible()
        for title in ALL_TITLES:
            with self.subTest(title=title):
                expect(self.help(title).locator("summary")).to_be_visible()
                expect(self.help(title).locator("p").first).to_be_hidden()

    def guide_link(self):
        return self.help("Drafts and handing in").get_by_role("link", name="Your first pattern")

    def test_only_a_short_sentence_shows_until_the_help_is_opened(self):
        self.open_simulator()

        self.expect_all_closed()

    def test_everything_can_be_open_at_the_same_time(self):
        self.open_simulator()
        expect(self.page.locator("details")).to_have_count(len(ALL_TITLES))

        for title in ALL_TITLES:
            self.open_help(title)

        expect(self.page.locator("details[open]")).to_have_count(len(ALL_TITLES))

    def test_the_help_and_its_link_work_even_if_python_cannot_start(self):
        self.context.route("**/engine/engine.py", lambda route: route.fulfill(status=404))
        self.open_page(REPO / "season")
        expect(self.message).to_contain_text("could not be loaded", timeout=START_TIMEOUT)

        self.expect_all_closed()
        for title in ALL_TITLES:
            expect(self.open_help(title).locator("p").first).to_be_visible()
        expect(self.guide_link()).to_have_attribute("href", re.compile("^https://github.com/"))

    def test_the_link_goes_to_a_guide_and_a_heading_that_exist_in_the_repo_of_the_page(self):
        settings = (REPO / "simulator" / "repo.js").read_text(encoding="utf-8")
        repo_name = re.search('REPO_NAME = "(.+)"', settings)[1]
        for name in [repo_name, "our-team/our-season"]:  # A season repo changes only this name.
            with self.subTest(repo=name):
                changed = settings.replace(repo_name, name)
                self.context.route(
                    "**/simulator/repo.js",
                    lambda route, _, text=changed: route.fulfill(
                        body=text, content_type="text/javascript"
                    ),
                )
                self.open_simulator()
                self.open_help("Drafts and handing in")

                address = self.guide_link().get_attribute("href", timeout=5000)

                start = f"https://github.com/{name}/blob/main/"
                self.assertTrue(address.startswith(start), address)
                path, _, heading = address.removeprefix(start).partition("#")
                self.assertTrue((REPO / path).is_file(), path)
                self.assertIn(heading, find_places(REPO / path))
        expect(self.guide_link()).to_contain_text("needs internet")

    def test_the_help_opens_and_closes_with_a_keyboard(self):
        self.open_simulator()

        self.page.keyboard.press("Tab")

        first = self.help("Getting started").locator("summary")
        expect(first).to_be_focused()
        expect(first).to_have_css("outline-style", "solid")  # The page's own outline.
        for title in ALL_TITLES:
            for key in ["Enter", "Space"]:
                with self.subTest(title=title, key=key):
                    words = self.help(title).locator("p").first
                    self.help(title).locator("summary").focus()
                    self.page.keyboard.press(key)
                    expect(words).to_be_visible()
                    self.page.keyboard.press(key)
                    expect(words).to_be_hidden()

    def test_the_help_opens_and_closes_with_a_touch(self):
        context = self.browser.new_context(has_touch=True)
        self.addCleanup(context.close)
        self.use_page(context.new_page())
        self.open_simulator()

        for title in ALL_TITLES:
            with self.subTest(title=title):
                words = self.help(title).locator("p").first
                self.help(title).locator("summary").tap()
                expect(words).to_be_visible()
                self.help(title).locator("summary").tap()
                expect(words).to_be_hidden()

    def test_opening_and_closing_the_help_leaves_the_draft_and_the_strip_alone(self):
        self.open_simulator()
        reset = self.page.get_by_role("button", name="Go back to the repo's version")
        self.open_and_close_all()
        expect(reset).to_be_disabled()  # There is still no draft.
        self.edit("fill(COLOR)\n    strip", "fill((time * 50 % 255, 0, 0))\n    strip")
        draft = self.editor.input_value()
        self.wait_until_the_strip_moves()

        self.open_and_close_all(after_each=self.wait_until_the_strip_moves)

        expect(self.editor).to_have_value(draft)
        expect(reset).to_be_enabled()
        self.reopen_simulator()
        expect(self.editor).to_have_value(draft)

    def open_and_close_all(self, after_each=lambda: None):
        for _ in ["open", "close"]:
            for title in ALL_TITLES:
                self.open_help(title)  # The second click closes it.
                after_each()

    def wait_until_the_strip_moves(self):
        self.page.wait_for_function(
            "color => getComputedStyle(document.querySelector('.led')).backgroundColor !== color",
            arg="rgb({}, {}, {})".format(*self.strip()[0]),
            timeout=5000,
        )

    def test_opening_the_help_beside_the_controls_leaves_them_as_they_are(self):
        # In any usual font, the help fits beside Show, but all three controls don't fit in one row.
        self.page.set_viewport_size({"width": 1150, "height": 800})
        self.open_simulator()
        controls = self.page.get_by_role("group").and_(self.page.locator("fieldset"))
        before = [control.bounding_box() for control in controls.all()]
        self.assertEqual(len(before), 3)
        show = before[-1]
        box = self.help("Alliance and Show").bounding_box()
        self.assertGreater(box["x"], show["x"] + show["width"])
        self.assertLess(box["y"], show["y"] + show["height"])

        self.open_help("Alliance and Show")

        self.assertEqual([control.bounding_box() for control in controls.all()], before)

    def test_the_first_change_in_the_help_works(self):
        # Longer than the starter's own strip, because a season can have more LEDs.
        self.open_simulator(layout=[LONG_LAYOUT[0], {**LONG_LAYOUT[1], "leds": 164}])
        first_change = self.open_help("Getting started").locator("pre")
        self.editor.fill("")
        expect(self.message).to_contain_text("mistake", timeout=5000)

        self.editor.fill(first_change.inner_text())

        purple = (60, 0, 60)
        self.expect_strip([purple] * 180)
        expect(self.message).to_be_empty()
        expect(self.limit_message).to_be_empty()

    def test_the_numbers_in_the_help_are_the_limits(self):
        self.open_simulator()

        words = self.open_help("Current and flashing").inner_text()

        self.assertIn(f"The limit is {MAX_AMPS} A.", words)
        self.assertIn(f"more than {MAX_FLASHES_PER_SECOND} times in one second", words)
        # No other number, because nothing would notice if that one gets old.
        for other in ["something like (1) to the file's name", "You need Python 3.10 or newer."]:
            self.assertIn(other, words)
            words = words.replace(other, "")  # Not a limit.
        numbers = re.findall(r"(?<!python)\d[\d.]*\b", words)
        self.assertEqual(numbers, [str(MAX_AMPS), str(MAX_FLASHES_PER_SECOND)])


if __name__ == "__main__":
    unittest.main()
