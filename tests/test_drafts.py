"""Tests for keeping a pattern and handing it in. They click and type in a real browser."""

import re
import unittest

from playwright.sync_api import expect

from tests.simulator_page import (
    CLIPBOARD,
    GREEN,
    OTHER_PATTERN,
    PATTERN,
    RED,
    REPO,
    SLOW_CLIPBOARD,
    START_TIMEOUT,
    SimulatorPageTest,
)

RED_PATTERN = PATTERN.replace("(0, 255, 0)", "(255, 0, 0)")


class DraftTest(SimulatorPageTest):
    def test_a_draft_is_still_there_after_the_page_is_closed_and_opened(self):
        self.open_simulator()
        self.edit("(0, 255, 0)", "(255, 0, 0)")

        self.reopen_simulator()  # Right away, without waiting for the strip.

        expect(self.editor).to_have_value(RED_PATTERN)
        self.expect_strip([RED] * 8)
        self.choose("TELEOP")
        expect(self.page.get_by_label("Pattern for TELEOP")).to_have_value(OTHER_PATTERN)

    def test_going_back_to_the_repos_version_asks_first(self):
        self.open_simulator()
        reset = self.page.get_by_role("button", name="Go back to the repo's version")
        expect(reset).to_be_hidden()  # There is no draft yet.
        self.edit("(0, 255, 0)", "(255, 0, 0)")
        question = self.page.get_by_role("dialog", name="Go back to the repo's version?")

        for answer in [
            lambda: question.get_by_role("button", name="Keep my draft").click(),
            lambda: self.page.keyboard.press("Escape"),
        ]:
            reset.click()
            expect(question).to_contain_text("This deletes your draft of aiming.py")
            answer()
            expect(question).to_be_hidden()
            expect(self.editor).to_have_value(RED_PATTERN)
        self.expect_strip([RED] * 8)

        reset.click()
        question.get_by_role("button", name="Delete my draft").click()

        expect(question).to_be_hidden()
        expect(self.editor).to_have_value(PATTERN)
        expect(self.editor).to_be_focused()
        expect(reset).to_be_hidden()
        self.expect_strip([GREEN] * 8)
        self.reopen_simulator()
        expect(self.editor).to_have_value(PATTERN)

    def test_download_gives_the_file_that_the_repo_would_hold(self):
        repo_file = 'NOTE = "Größe, 緑, 🟢"  # No line end after the last line.\n\n' + PATTERN[:-1]
        # On Windows, Git can end the lines of its copy in another way than the repo does.
        self.open_simulator(pattern=repo_file.replace("\n", "\r\n"))
        self.assertIn(b"\r\n", self.pattern_file.read_bytes())

        self.assertEqual(self.download(), ("aiming.py", repo_file.encode()))

        self.edit("(0, 255, 0)", "(255, 0, 0)")

        changed = repo_file.replace("(0, 255, 0)", "(255, 0, 0)")
        self.assertEqual(self.download(), ("aiming.py", changed.encode()))

        self.choose("TELEOP")

        self.assertEqual(self.download(), ("teleop.py", OTHER_PATTERN.encode()))

    def test_copy_pattern_copies_all_of_it(self):
        self.context.add_init_script(CLIPBOARD)
        self.open_simulator()
        self.edit("(0, 255, 0)", "(255, 0, 0)")
        copy = self.page.get_by_role("button", name="Copy pattern")
        copied = self.page.get_by_role("status").and_(self.page.get_by_text("Copied."))

        copy.click()

        expect(copied).to_be_visible()
        self.assertEqual(self.page.evaluate("copied"), RED_PATTERN)
        self.edit("(255, 0, 0)", "(0, 0, 255)")
        expect(copied).to_have_count(0)  # The clipboard has the old text.

        self.choose("TELEOP")
        copy.click()

        expect(copied).to_be_visible()
        self.assertEqual(self.page.evaluate("copied"), OTHER_PATTERN)
        self.choose("AIMING")
        expect(copied).to_have_count(0)

    def test_a_copy_of_the_pattern_that_fails_says_what_to_do(self):
        self.context.add_init_script(CLIPBOARD)
        self.open_simulator()
        self.page.evaluate(
            """() => {
                navigator.clipboard.writeText = async () => { throw new Error("Not allowed."); };
            }"""
        )

        self.page.get_by_role("button", name="Copy pattern").click()

        expect(self.page.get_by_text("Select the whole pattern and copy it")).to_be_visible()

    def test_a_slow_copy_says_nothing_after_the_pattern_changes(self):
        self.context.add_init_script(CLIPBOARD)
        self.open_simulator()
        for change in [
            lambda: self.edit("(0, 255, 0)", "(255, 0, 0)"),
            lambda: self.choose("TELEOP"),
        ]:
            self.page.evaluate(f"() => {{ {SLOW_CLIPBOARD} }}")
            self.page.get_by_role("button", name="Copy pattern").click()
            change()

            self.page.evaluate(  # The page has handled it when the timer ends.
                """async () => {
                    copies[0].finish();
                    await new Promise((done) => setTimeout(done));
                }"""
            )

            expect(self.page.locator("#copy-status")).to_be_empty()

    def test_copying_moves_nothing(self):
        self.context.add_init_script(CLIPBOARD)
        for width in [1280, 320]:
            with self.subTest(width=width):
                self.page.set_viewport_size({"width": width, "height": 800})
                self.open_simulator()
                self.edit("(0, 255, 0)", "(255, 0, 0)")
                link = self.page.get_by_role("link", name="on GitHub")
                before = self.find_place(link)

                self.page.get_by_role("button", name="Copy pattern").click()

                expect(self.page.get_by_text("Copied.")).to_be_visible()
                self.assertEqual(self.find_place(link), before)
                self.delete_draft()

    def test_there_is_no_copy_pattern_button_if_the_browser_cannot_copy(self):
        self.context.add_init_script(
            "Object.defineProperty(navigator, 'clipboard', { value: undefined });"
        )
        self.open_simulator()

        expect(self.page.get_by_role("button", name="Download")).to_be_visible()
        expect(self.page.get_by_role("button", name="Copy pattern")).to_be_hidden()

    def test_the_github_link_opens_the_page_of_the_pattern_being_edited(self):
        # Each season repo changes this name.
        settings = (REPO / "simulator" / "repo.js").read_text(encoding="utf-8")
        repo_name = re.search('REPO_NAME = "(.+)"', settings)[1]
        self.context.route("https://github.com/**", lambda route: route.fulfill(body="A page"))
        self.open_simulator()
        link = self.page.get_by_role("link", name="on GitHub")
        for mode, file in [("AIMING", "aiming.py"), ("TELEOP", "teleop.py")]:
            with self.subTest(mode=mode):
                self.choose(mode)

                expect(link).to_contain_text(f"Open {file} on GitHub")
                with self.page.expect_popup(timeout=5000) as waiting:
                    link.click()
                page = f"https://github.com/{repo_name}/blob/main/season/patterns/{file}"
                expect(waiting.value).to_have_url(page)

    def test_a_broken_draft_can_be_fixed_after_opening_the_page_again(self):
        self.open_simulator()
        line = 'strip["ring"].fill(COLOR)'
        for wrong, problem in [
            ("import os; os._exit(1)", "The AIMING pattern made Python stop."),
            ("oops", "The AIMING pattern has a mistake on line 5 of aiming.py."),
        ]:
            with self.subTest(wrong=wrong):
                self.edit(line, wrong)

                self.reopen_simulator()

                expect(self.editor).to_have_value(PATTERN.replace(line, wrong))
                expect(self.mistake).to_contain_text(problem, timeout=15_000)
                self.expect_strip([RED] * 8, timeout=START_TIMEOUT / 1000)
                self.edit(wrong, line)
                self.expect_strip([GREEN] * 8)
                expect(self.mistake).to_be_empty()

    def test_a_stuck_draft_can_be_changed_or_deleted_after_opening_the_page_again(self):
        self.open_simulator()
        stuck_pattern = PATTERN.replace("def draw", "while True: pass\ndef draw")
        self.editor.fill(stuck_pattern)
        self.reopen_simulator()

        # The editor works even before the page notices that Python is stuck.
        expect(self.editor).to_have_value(stuck_pattern)
        self.editor.fill(stuck_pattern + "# Still thinking")
        expect(self.mistake).to_contain_text("The AIMING pattern took too long.", timeout=15_000)
        self.delete_draft()

        expect(self.editor).to_have_value(PATTERN)
        self.expect_strip([GREEN] * 8, timeout=START_TIMEOUT / 1000)
        expect(self.mistake).to_be_empty()

    def test_a_draft_stays_when_the_repos_version_changes(self):
        self.open_simulator()
        self.edit("(0, 255, 0)", "(255, 0, 0)")
        expect(self.draft_warning).to_be_empty()

        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")
        self.reopen_simulator()

        expect(self.editor).to_have_value(RED_PATTERN)
        expect(self.draft_warning).to_have_text(
            "aiming.py has changed since you started this draft. The strip still shows your draft. "
            "To see the changed file, go back to the repo's version."
        )
        self.choose("TELEOP")
        expect(self.draft_warning).to_be_empty()
        self.choose("AIMING")
        expect(self.draft_warning).to_contain_text("aiming.py has changed")

        self.delete_draft()

        expect(self.editor).to_have_value(OTHER_PATTERN)
        expect(self.draft_warning).to_be_empty()

    def test_a_draft_ends_when_the_repo_has_the_same_text(self):
        self.open_simulator()
        self.edit("(0, 255, 0)", "(255, 0, 0)")
        self.pattern_file.write_text(RED_PATTERN, encoding="utf-8")
        self.reopen_simulator()

        expect(self.editor).to_have_value(RED_PATTERN)
        expect(self.page.get_by_role("button", name="Go back")).to_be_hidden()

        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")
        self.reopen_simulator()

        expect(self.editor).to_have_value(OTHER_PATTERN)

    def test_a_browser_that_cannot_keep_a_draft_says_so(self):
        for blocked in [
            "Storage.prototype.setItem = () => { throw new Error('It is full.'); }",
            "Object.defineProperty(window, 'localStorage', { get() { throw new Error('No.'); } })",
        ]:
            with self.subTest(blocked=blocked):
                self.use_page(self.context.new_page())
                self.page.add_init_script(blocked)
                self.open_simulator()
                self.edit("(0, 255, 0)", "(255, 0, 0)")

                self.expect_strip([RED] * 8)
                warning = (
                    "This browser can't keep your draft. Download it before you close the page."
                )
                expect(self.draft_warning).to_have_text(warning)
                expect(self.page.get_by_text("Your changes are kept")).to_have_count(0)
                self.choose("TELEOP")
                expect(self.draft_warning).to_be_empty()
                self.choose("AIMING")
                expect(self.editor).to_have_value(RED_PATTERN)
                expect(self.draft_warning).to_have_text(warning)

    def open_second_page(self):
        """Open the simulator again beside the first page. Return both pages."""
        first = self.page
        self.use_page(self.context.new_page())
        self.page.goto(self.site + "simulator/")
        self.wait_until_ready()
        return first, self.page

    def test_two_open_pages_show_the_same_draft(self):
        self.open_simulator()
        first, second = self.open_second_page()
        self.edit("(0, 255, 0)", "(255, 0, 0)")
        self.use_page(first)
        expect(self.editor).to_have_value(RED_PATTERN)
        self.expect_strip([RED] * 8)

        # A question about the old text goes away when the other page changes the text.
        self.page.get_by_role("button", name="Go back to the repo's version").click()
        expect(self.page.get_by_role("dialog")).to_be_visible()
        self.use_page(second)
        self.edit("(255, 0, 0)", "(0, 0, 255)")
        self.use_page(first)
        expect(self.page.get_by_role("dialog")).to_be_hidden()
        expect(self.editor).to_have_value(PATTERN.replace("(0, 255, 0)", "(0, 0, 255)"))

    def test_a_page_that_cannot_keep_its_draft_never_loses_text_to_another_page(self):
        self.open_simulator()
        first, second = self.open_second_page()
        self.use_page(first)
        self.page.evaluate(
            """() => {
                window.setItem = Storage.prototype.setItem;
                Storage.prototype.setItem = () => { throw new Error('It is full.'); };
            }"""
        )
        self.edit("(0, 255, 0)", "(255, 0, 0)")
        self.use_page(second)
        blue_pattern = PATTERN.replace("(0, 255, 0)", "(0, 0, 255)")
        self.editor.fill(blue_pattern)
        self.use_page(first)
        self.page.wait_for_timeout(300)  # Long enough for the other page's text to arrive.

        expect(self.editor).to_have_value(RED_PATTERN)
        expect(self.draft_warning).to_contain_text("This browser can't keep your draft.")

        # Even when there is room again, this page doesn't replace the other page's draft.
        self.page.evaluate("() => { Storage.prototype.setItem = window.setItem; }")
        self.edit("(255, 0, 0)", "(255, 0, 1)")
        expect(self.draft_warning).to_contain_text("This browser can't keep your draft.")
        self.reopen_simulator()
        expect(self.editor).to_have_value(blue_pattern)


if __name__ == "__main__":
    unittest.main()
