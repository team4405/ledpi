"""Tests for the page from a public host, when the network is off or the host has changed."""

import unittest

from playwright.sync_api import expect

from tests.simulator_page import (
    GREEN,
    OTHER_PATTERN,
    PATTERN,
    RED,
    REPO,
    START_TIMEOUT,
    SimulatorPageTest,
    SiteHandler,
)


class HostHandler(SiteHandler):
    """A public host that can get new files, and can go wrong."""

    def translate_path(self, path):
        file = f"{path}index.html" if path.endswith("/") else path
        deployed = self.season / "deployed" / file.lstrip("/")
        return str(deployed) if deployed.is_file() else super().translate_path(path)

    def do_GET(self):
        problem = getattr(self.server, "problem", None)
        if problem == "busy":
            self.send_error(503)
        elif problem == "only the first file" and self.path != "/simulator/":
            pass  # Without an answer, the browser sees that the connection is gone.
        else:
            super().do_GET()


class LongCacheHandler(HostHandler):
    """A host that lets the browser use a file for ten minutes without asking again."""

    cache_control = "public, max-age=600"


class HostedPageTest(SimulatorPageTest):
    # Any name but the laptop's own address stands for the public host. The browser
    # finds a name that ends in .localhost on this computer, and trusts it like https.
    host = "host.localhost"
    site_handler = HostHandler

    def use_page(self, page):
        super().use_page(page)
        self.offline_note = page.get_by_role("status").and_(page.locator("#offline-note"))
        self.kept_copy_warning = page.get_by_text("This is the copy that your browser kept.")

    def wait_until_kept(self):
        """Wait until the page says that it works without internet."""
        expect(self.offline_note).to_have_text(
            "This page now also works without internet on this computer.", timeout=START_TIMEOUT
        )

    def turn_network_off(self):
        """Take the host away, so no request can reach it from any part of the browser."""
        self.server.shutdown()
        self.server.server_close()

    def deploy(self, path, old, new):
        """Change a file on the host, as when somebody's change is merged."""
        source = (REPO / path).read_text(encoding="utf-8")
        self.assertIn(old, source)
        file = self.pattern_file.parents[1] / "deployed" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(source.replace(old, new), encoding="utf-8")

    def open_before_keeping(self):
        """Open the page again, but stop just before it keeps its files. Return a way to go on."""
        self.context.add_init_script(
            """
            const container = navigator.serviceWorker;
            const register = container.register.bind(container);
            const waiting = new Promise((resolve) => { window.goOn = resolve; });
            container.register = (...options) => waiting.then(() => register(...options));
            """
        )
        self.reopen_simulator()
        return lambda: self.page.evaluate("goOn()")

    def make_python_stuck(self):
        """Give the pattern an endless loop, so that Python has to load again. Then fix it."""
        self.edit("def draw", "while True: pass\ndef draw")
        expect(self.message).to_contain_text("The AIMING pattern took too long.", timeout=15_000)
        self.edit("while True: pass\n", "")
        expect(self.message).to_be_empty(timeout=START_TIMEOUT)

    def test_the_page_opens_again_with_the_network_off(self):
        self.open_simulator()
        self.wait_until_kept()
        expect(self.kept_copy_warning).to_be_hidden()
        self.turn_network_off()

        self.reopen_simulator()

        self.expect_strip([GREEN] * 8)
        expect(self.kept_copy_warning).to_contain_text("Patterns may have changed since then.")
        self.check_keeping_and_handing_in()

    def test_a_host_that_does_not_help_is_the_same_as_no_network(self):
        self.open_simulator()
        self.wait_until_kept()
        for name, break_host in [
            ("busy", lambda: setattr(self.server, "problem", "busy")),
            # It still takes requests, but it never answers.
            ("silent", lambda: self.server.shutdown()),
        ]:
            with self.subTest(host=name):
                break_host()

                self.reopen_simulator()

                self.expect_strip([GREEN] * 8)
                expect(self.kept_copy_warning).to_be_visible()

    def test_the_kept_copy_opens_even_if_the_browser_still_has_the_page_itself(self):
        self.site_handler = LongCacheHandler
        self.open_simulator()
        self.wait_until_kept()
        self.turn_network_off()

        self.reopen_simulator()

        self.expect_strip([GREEN] * 8)
        expect(self.kept_copy_warning).to_be_visible()

    def test_a_visit_to_index_html_keeps_one_version(self):
        self.open_simulator()
        self.wait_until_kept()
        # In the new version, the page and its script need each other.
        self.deploy("simulator/index.html", 'id="download"', 'id="new-download"')
        self.deploy("simulator/editor.js", '"#download"', '"#new-download"')
        self.page.goto(self.site + "simulator/index.html")
        self.wait_until_kept()
        self.turn_network_off()

        self.reopen_simulator()

        self.expect_strip([GREEN] * 8)
        expect(self.page.locator("#new-download")).to_be_enabled()

    def test_a_changed_file_shows_when_the_network_is_on(self):
        self.open_simulator()
        self.wait_until_kept()
        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")

        self.reopen_simulator()

        expect(self.editor).to_have_value(OTHER_PATTERN)
        self.expect_strip([RED] * 8)
        self.wait_until_kept()
        self.turn_network_off()

        self.reopen_simulator()

        expect(self.editor).to_have_value(OTHER_PATTERN)

    def test_the_kept_copy_has_a_link_to_the_newest_version(self):
        self.open_simulator()
        self.wait_until_kept()
        self.server.problem = "busy"
        self.requests.clear()
        self.reopen_simulator()
        self.expect_strip([GREEN] * 8)
        kept = (self.site + "simulator/kept/", "data:")
        elsewhere = {url for url in self.requests if not url.startswith(kept)}
        self.assertEqual(elsewhere, {self.site + "simulator/"})  # The try at the host.
        self.server.problem = None
        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")

        self.page.get_by_role("link", name="Look for the newest version").click()

        expect(self.editor).to_have_value(OTHER_PATTERN, timeout=START_TIMEOUT)
        expect(self.kept_copy_warning).to_be_hidden()

    def test_a_new_version_does_not_mix_with_an_open_page(self):
        self.open_simulator()
        go_on = self.open_before_keeping()
        # The new version needs a file that the open page doesn't know.
        self.deploy("simulator/editor.js", "import {", 'import "./new.js";\nimport {')
        self.deploy("simulator/repo.js", "", "")
        (self.pattern_file.parents[1] / "deployed/simulator/repo.js").rename(
            self.pattern_file.parents[1] / "deployed/simulator/new.js"
        )
        self.deploy("engine/limits.py", "MAX_BRIGHTNESS = 0.5", "MAX_BRIGHTNESS = 0.25")
        go_on()
        self.wait_until_kept()

        self.make_python_stuck()

        self.expect_strip([GREEN] * 8)  # Still the old limit, with the old page.
        self.turn_network_off()
        self.reopen_simulator()
        self.expect_strip([GREEN] * 8)

    def test_an_incomplete_new_copy_leaves_the_old_one(self):
        self.open_simulator()
        self.wait_until_kept()
        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")
        go_on = self.open_before_keeping()
        expect(self.editor).to_have_value(OTHER_PATTERN)
        self.turn_network_off()
        self.context.new_cdp_session(self.page).send("Network.clearBrowserCache")
        go_on()
        expect(self.offline_note).to_contain_text("couldn't keep")

        self.reopen_simulator()

        expect(self.editor).to_have_value(PATTERN)
        self.expect_strip([GREEN] * 8)
        expect(self.kept_copy_warning).to_be_visible()

    def test_the_kept_copy_never_ends_a_draft_that_has_the_old_text(self):
        self.open_simulator()
        self.wait_until_kept()
        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")
        self.open_before_keeping()  # It never goes on, so the old copy stays.
        self.editor.fill(PATTERN)  # The student wants the old text back.
        self.server.problem = "busy"
        self.reopen_simulator()
        expect(self.editor).to_have_value(PATTERN)
        self.server.problem = None

        self.reopen_simulator()

        expect(self.editor).to_have_value(PATTERN)

    def test_a_browser_that_cannot_keep_the_page_says_so(self):
        self.page.add_init_script(
            "navigator.serviceWorker.register = () => Promise.reject(new Error('Not here.'))"
        )
        self.open_simulator()

        expect(self.offline_note).to_have_text(
            "This page can't be kept for use without internet in this browser."
        )

    def test_a_page_that_loads_only_partly_says_so(self):
        self.open_simulator()
        self.wait_until_kept()
        self.server.problem = "only the first file"

        self.page.reload()

        expect(self.message).to_contain_text("Part of the page didn't load. Reload it")
        self.turn_network_off()
        self.page.reload()
        self.wait_until_ready()
        expect(self.kept_copy_warning).to_be_visible()


if __name__ == "__main__":
    unittest.main()
