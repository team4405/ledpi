"""Tests for the glossary under the strip and the editor. They try its examples in a real browser."""

import re
import unittest
from inspect import getmembers, signature

from playwright.sync_api import expect

from engine.strip import Section, Strip
from season_check import check_season
from season_check.java_file import JAVA_FILE
from tests.seasons import write_season
from tests.simulator_page import (
    BLUE,
    CLIPBOARD,
    GREEN,
    REPO,
    SLOW_CLIPBOARD,
    START_TIMEOUT,
    SimulatorPageTest,
)

# The rows that aren't about a helper.
OTHER_ROWS = {"strip", "alliance", "time", "Colors"}

# Longer than the starter's own strip, so that the examples also stay inside the current limit
# in a season with more LEDs. A name with quotes is hard to write in an example.
LAYOUT = [
    {"name": "the driver's \"left\" side", "leds": 16, "center": (50, 65), "radius": 12},
    {"name": "side", "leds": 164, "start": (0, 0), "end": (0, 100)},
]

# An example goes on a new line at the end of this one.
DARK_BLUE = (0, 0, 20)
PATTERN = """\
def draw(strip, alliance, time):
    strip.fill((0, 0, 40))
"""


def find_helpers(drawable):
    """Return each helper of the strip or a section, with its options and their normal values."""
    return {
        name: list(map(str, signature(helper).parameters.values()))[1:]
        for name, helper in getmembers(drawable, callable)
        if not name.startswith("_")
    }


class GlossaryTest(SimulatorPageTest):
    def setUp(self):
        super().setUp()
        self.context.add_init_script(CLIPBOARD)

    def rows(self):
        """Return each row of the glossary, by the name that its line starts with."""
        glossary = self.page.get_by_role("region", name="What you can use in a pattern")
        rows = glossary.locator("details").all()
        return {row.locator("summary > :first-child").inner_text(): row for row in rows}

    def expect_copied(self, row):
        """Check that this row says so, and that its own example is on the clipboard."""
        expect(row.get_by_role("status")).to_have_text("Copied.", timeout=5000)
        example = row.locator("pre").text_content()
        self.assertEqual(self.page.evaluate("copied"), example)
        return example

    def paste_example(self, row):
        """Copy this row's example with its button, and paste it at the end of the pattern."""
        self.editor.fill(PATTERN)
        self.expect_strip([DARK_BLUE] * 180)
        row.locator("summary").click()
        row.get_by_role("button").click(timeout=5000)
        example = self.expect_copied(row)
        self.editor.evaluate("editor => editor.setSelectionRange(1e6, 1e6)")
        self.editor.focus()
        self.page.keyboard.insert_text(self.page.evaluate("copied"))
        expect(self.editor).to_have_value(PATTERN + example)

    def test_the_glossary_has_every_helper_with_its_options_and_normal_values(self):
        self.open_simulator()

        found = {
            name: row.locator("li > code:first-child").all_text_contents()
            for name, row in self.rows().items()
            if name not in OTHER_ROWS
        }

        for drawable in (Strip, Section):
            with self.subTest(drawable=drawable.__name__):
                self.assertEqual(found, find_helpers(drawable))

    def test_the_helpers_and_the_rest_are_in_two_groups_with_names(self):
        self.open_simulator()
        for title, wanted in [
            ("Strip helpers", find_helpers(Strip).keys()),
            ("Parts of a pattern", OTHER_ROWS),
        ]:
            with self.subTest(group=title):
                heading = self.page.get_by_role("heading", name=title, exact=True)
                group = self.page.locator(".groups > div").filter(has=heading)

                found = group.locator("summary > :first-child").all_inner_texts()

                self.assertEqual(sorted(found), sorted(wanted))

    def test_the_table_in_the_readme_has_every_helper_with_its_options_and_normal_values(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        table = readme.partition("\n| Helper | What it does |\n")[2].partition("\n\n")[0]

        found = re.findall(r"^\| `(\w+)\((.*?)\)` \|", table, re.MULTILINE)

        found = {name: options.split(", ") for name, options in found}
        for drawable in (Strip, Section):
            with self.subTest(drawable=drawable.__name__):
                self.assertEqual(found, find_helpers(drawable))

    def test_every_example_works_when_it_is_copied_into_a_pattern(self):
        self.open_simulator(PATTERN, LAYOUT)
        rows = self.rows()
        self.assertLess(OTHER_ROWS, rows.keys())

        for name, row in rows.items():
            with self.subTest(example=name):
                self.paste_example(row)

                self.page.wait_for_function(  # The strip shows something else.
                    "color => getComputedStyle(document.querySelector('.led')).backgroundColor"
                    " !== color",
                    arg="rgb({}, {}, {})".format(*DARK_BLUE),
                    timeout=5000,
                )
                expect(self.mistake).to_be_empty()
                expect(self.limit_message).to_be_empty()

    def test_the_check_finds_nothing_wrong_with_the_examples(self):
        self.open_simulator(PATTERN, LAYOUT)
        patterns = {}
        for name, row in self.rows().items():
            self.paste_example(row)
            patterns[f"{name.upper()}_EXAMPLE"] = self.editor.input_value()
        self.assertGreater(len(patterns), len(OTHER_ROWS))
        season = self.new_folder()
        write_season(season, LAYOUT, patterns)

        problems = check_season(season)

        # Flashing is a problem, and so is needing more current than the limit.
        self.assertEqual([one for one in problems if one.file != JAVA_FILE], [])

    def test_every_example_can_be_copied_with_only_a_keyboard(self):
        self.open_simulator(PATTERN, LAYOUT)

        for name, row in self.rows().items():
            with self.subTest(example=name):
                row.locator("summary").focus()
                self.page.keyboard.press("Enter")
                self.page.keyboard.press("Tab")
                button = row.get_by_role("button", name=f"Copy the {name} example", exact=True)
                expect(button).to_be_focused(timeout=5000)
                self.page.keyboard.press("Enter")

                self.expect_copied(row)
                said = self.page.get_by_text("Copied.")
                expect(said).to_have_count(1)  # Not in the rows from before.

    def test_copying_leaves_the_draft_alone(self):
        self.open_simulator(PATTERN, LAYOUT)
        reset = self.page.get_by_role("button", name="Go back to the repo's version")
        for name, draft in [("fill", PATTERN), ("chase", PATTERN + "    # Mine.\n")]:
            with self.subTest(draft=draft):
                self.editor.fill(draft)
                row = self.rows()[name]
                row.locator("summary").click()

                row.get_by_role("button").click(timeout=5000)

                self.expect_copied(row)
                expect(self.editor).to_have_value(draft)
                expect(reset).to_be_visible(visible=draft != PATTERN)  # Only with a draft.
        self.reopen_simulator()
        expect(self.editor).to_have_value(draft)

    def test_a_copy_that_fails_says_what_to_do(self):
        self.context.add_init_script(
            "navigator.clipboard.writeText = async () => { throw new Error('Not allowed.'); };"
        )
        self.open_simulator()
        row = self.rows()["fill"]
        row.locator("summary").click()

        row.get_by_role("button").click(timeout=5000)

        expect(row.get_by_role("status")).to_contain_text("copy it by hand", timeout=5000)

    def test_a_slow_copy_says_nothing_after_a_click_in_another_row(self):
        self.context.add_init_script(SLOW_CLIPBOARD)
        for end in ["finish", "fail"]:
            with self.subTest(slow_copy=end):
                self.open_simulator()
                slow, last = [self.rows()[name] for name in ["fill", "chase"]]
                for row in [slow, last]:
                    row.locator("summary").click()
                    row.get_by_role("button").click(timeout=5000)

                self.end_the_last_copy_first(end)

                expect(last.get_by_role("status")).to_have_text("Copied.")
                expect(slow.get_by_role("status")).to_be_empty()

    def test_the_last_click_in_a_row_decides_what_it_says(self):
        self.context.add_init_script(SLOW_CLIPBOARD)
        self.open_simulator()
        row = self.rows()["fill"]
        row.locator("summary").click()
        for _ in range(2):
            row.get_by_role("button").click(timeout=5000)

        self.end_the_last_copy_first("fail")

        expect(row.get_by_role("status")).to_have_text("Copied.")

    def end_the_last_copy_first(self, end):
        """End two slow copies: the second one works, and then the first one ends in this way."""
        self.page.evaluate(  # The page has handled both when the timer ends.
            """async (end) => {
                copies[1].finish();
                copies[0][end]();
                await new Promise((done) => setTimeout(done));
            }""",
            end,
        )

    def test_there_is_no_button_if_the_browser_cannot_copy(self):
        self.context.add_init_script(
            "Object.defineProperty(navigator, 'clipboard', { value: undefined });"
        )
        self.open_simulator()

        for name, row in self.rows().items():
            with self.subTest(example=name):
                row.locator("summary").click()
                expect(row.locator("pre")).to_be_visible()
                expect(row.locator("button")).to_have_count(0)

    def test_the_example_with_a_section_shows_only_when_its_name_is_known(self):
        self.context.route("**/engine/engine.py", lambda route: route.fulfill(status=404))
        self.open_page(REPO / "season")
        expect(self.message).to_contain_text("could not be loaded", timeout=START_TIMEOUT)

        row = self.rows()["strip"]
        row.locator("summary").click()

        expect(row.get_by_text("shows when the simulator has started")).to_be_visible()
        expect(row.locator("pre")).to_be_hidden()
        expect(row.get_by_role("button")).to_be_hidden()
        # The other examples can already be copied.
        fill = self.rows()["fill"]
        fill.locator("summary").click()
        fill.get_by_role("button").click(timeout=5000)
        self.expect_copied(fill)
        self.context.unroute("**/engine/engine.py")
        self.open_simulator(PATTERN, LAYOUT)
        row = self.rows()["strip"]
        self.paste_example(row)
        self.expect_strip([GREEN] * 16 + [BLUE] * 164)
        expect(row.get_by_text("shows when the simulator has started")).to_be_hidden()
        name = r'''"the driver's \"left\" side"'''
        expect(row.locator("pre")).to_contain_text(f"strip[{name}].fill(")


if __name__ == "__main__":
    unittest.main()
