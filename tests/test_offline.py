"""Tests for the page from a public host, when the network is off or the host has changed."""

import threading
import tomllib
import unittest
import urllib.request

from playwright.sync_api import expect

from tests.seasons import write_season
from tests.simulator_page import (
    GREEN,
    LAYOUT,
    OTHER_PATTERN,
    PATTERN,
    RED,
    REPO,
    START_TIMEOUT,
    SimulatorPageTest,
    SiteHandler,
)


# How the names of the page's files end. The page itself ends in a slash.
ALL_FILES = (".css", ".js", ".mjs", ".py", ".wasm", ".zip", ".json", ".svg")

# The real host's own rules.
REDIRECTS = tomllib.loads((REPO / "netlify.toml").read_text(encoding="utf-8"))["redirects"]


def find_redirect(address):
    """Return the first rule for this address, or None. A * at the end stands for anything."""
    for rule in REDIRECTS:
        start, star, _ = rule["from"].partition("*")
        if address == start or (star and address.startswith(start)):
            return rule
    return None


class HostHandler(SiteHandler):
    """A public host that can get new files, and can go wrong."""

    def translate_path(self, path):
        file = f"{path}index.html" if path.endswith("/") else path
        deployed = self.season / "deployed" / file.lstrip("/")
        return str(deployed) if deployed.is_file() else super().translate_path(path)

    def do_GET(self):
        problem = getattr(self.server, "problem", None)
        redirect = find_redirect(self.path)
        if problem == "busy":
            self.send_error(503)
        elif redirect:
            self.send_response(redirect["status"])
            self.send_header("Location", redirect["to"])
            self.end_headers()
        elif problem == "only the first file" and self.path != "/simulator/":
            pass  # Without an answer, the browser sees that the connection is gone.
        else:
            if self.path.endswith(getattr(self.server, "hanging", ())):
                self.server.go_on.wait()
            if not self.path.endswith(getattr(self.server, "failing", ())):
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
        # Screen readers read it when it shows, because it is in a status.
        self.kept_copy_link = page.get_by_role("status").get_by_role(
            "link", name="open the copy that your browser kept"
        )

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

    def let_files_hang(self, *endings):
        """Let these files neither arrive nor fail from now on. Return a way to go on."""
        self.server.go_on = threading.Event()
        self.server.hanging = endings
        return self.server.go_on.set

    def reload_without_service_worker(self):
        """Reload the page as with Ctrl+Shift+R. Don't wait until it has loaded."""
        with self.page.expect_event("framenavigated"):
            self.context.new_cdp_session(self.page).send("Page.reload", {"ignoreCache": True})

    def python_starts(self):
        """The requests for the file that starts Python."""
        return [url for url in self.requests if url.endswith("/worker.js")]

    def let_time_pass(self, seconds):
        """Make the waiting page's clock jump ahead."""
        expect(self.message).to_contain_text("Starting Python.")
        self.page.clock.fast_forward(1000 * seconds)
        self.page.wait_for_timeout(500)  # Real time, for what the page does then.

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
        self.expect_logo()
        expect(self.kept_copy_warning).to_contain_text("Patterns may have changed since then.")
        self.page.get_by_text("Drafts and handing in", exact=True).click()
        expect(self.page.get_by_role("link", name="needs internet")).to_be_visible()
        self.page.get_by_text("strip: the whole strip").click()
        expect(self.page.get_by_text('strip["ring"].fill(')).to_be_visible()
        self.check_keeping_and_handing_in()

    def test_the_kept_copy_has_the_logo_even_if_it_was_slow(self):
        self.open_simulator()
        self.wait_until_kept()
        self.page.evaluate("caches.delete('simulator')")
        # The page's own request for it never gets an answer. The service worker's does.
        self.page.route("**/logo.svg", lambda route: None)
        self.page.reload(wait_until="commit")
        self.wait_until_kept()
        self.turn_network_off()

        self.reopen_simulator()

        expect(self.kept_copy_warning).to_be_visible()
        self.expect_logo()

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

    def test_a_page_whose_files_never_arrive_has_a_link_to_the_kept_copy(self):
        self.open_simulator()
        self.wait_until_kept()
        self.let_files_hang(*ALL_FILES)
        self.page.clock.install()
        for name, reload in [
            ("normal", lambda: self.page.reload(wait_until="commit")),
            ("without the service worker", self.reload_without_service_worker),
        ]:
            with self.subTest(reload=name):
                reload()
                self.let_time_pass(15)  # A slow start on a slow computer.
                expect(self.kept_copy_link).to_be_hidden()
                self.let_time_pass(15)

                # A click needs a page that is drawn, and not only loaded.
                self.kept_copy_link.click(timeout=5000)

                self.wait_until_ready()
                self.expect_strip([GREEN] * 8)
                expect(self.kept_copy_warning).to_be_visible()

    def test_the_link_to_the_kept_copy_goes_away_when_the_files_arrive(self):
        self.open_simulator()
        self.wait_until_kept()
        go_on = self.let_files_hang(*ALL_FILES)
        self.page.clock.install()
        self.page.reload(wait_until="commit")
        self.let_time_pass(30)
        expect(self.kept_copy_link).to_be_visible()

        go_on()

        self.wait_until_ready()
        self.expect_strip([GREEN] * 8)
        expect(self.kept_copy_link).to_be_hidden()

    def test_the_page_never_starts_without_its_styles(self):
        # If it did, it would keep the other files of this version, next to old styles.
        self.open_simulator()
        self.wait_until_kept()
        go_on = self.let_files_hang(".css")
        self.page.clock.install()
        self.requests.clear()
        self.page.reload(wait_until="commit")
        self.let_time_pass(30)
        expect(self.kept_copy_link).to_be_visible()
        self.page.wait_for_timeout(2000)
        self.assertEqual(self.python_starts(), [])

        go_on()

        self.wait_until_ready()
        expect(self.kept_copy_link).to_be_hidden()

    def test_a_page_whose_styles_fail_does_not_start_or_keep_anything(self):
        self.open_simulator()
        self.wait_until_kept()
        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")
        self.server.failing = (".css",)
        self.requests.clear()
        for name, hangs in [("at once", False), ("after the link shows", True)]:
            with self.subTest(fails=name):
                self.use_page(self.context.new_page())
                # Show the link soon. A pretend clock would also hide which files the page loaded.
                self.page.add_init_script(
                    """
                    const wait = window.setTimeout;
                    window.setTimeout = (call, time) => wait(call, time > 10_000 ? 500 : time);
                    """
                )
                fail = self.let_files_hang(*[".css"] if hangs else [])
                self.page.goto(self.site + "simulator/", wait_until="commit")
                expect(self.kept_copy_link).to_be_visible()
                fail()

                expect(self.message).to_contain_text(
                    "Reload the page to try again.", timeout=START_TIMEOUT
                )
                self.assertEqual(self.python_starts(), [])
                expect(self.kept_copy_link).to_be_visible()
        self.turn_network_off()

        self.reopen_simulator()

        expect(self.editor).to_have_value(PATTERN)  # Still the old copy.
        self.expect_strip([GREEN] * 8)

    def test_a_page_that_started_never_shows_the_link_to_the_kept_copy(self):
        self.open_simulator()
        self.wait_until_kept()
        self.page.clock.install()
        self.page.reload()
        self.wait_until_ready()

        self.page.clock.fast_forward(60_000)
        self.page.wait_for_timeout(500)

        expect(self.kept_copy_link).to_be_hidden()

    def test_only_a_browser_that_can_open_the_kept_copy_has_the_link(self):
        self.page.clock.install()
        # The page waits for Python, which never starts.
        self.context.add_init_script("window.Worker = class { postMessage() {} };")
        folder = self.new_folder()
        write_season(folder, LAYOUT, {"AIMING": PATTERN})
        for name, host in [("first visit", self.host), ("laptop", "127.0.0.1")]:
            with self.subTest(page=name):
                self.host = host
                self.open_page(folder)
                self.let_time_pass(60)
                expect(self.kept_copy_link).to_be_hidden()

    def test_the_kept_copy_has_no_link_to_itself(self):
        self.open_simulator()
        self.wait_until_kept()
        self.page.clock.install()
        self.page.add_init_script("window.Worker = class { postMessage() {} };")

        self.page.goto(self.site + "simulator/kept/simulator/")
        self.let_time_pass(60)

        expect(self.kept_copy_warning).to_be_visible()
        expect(self.kept_copy_link).to_be_hidden()

    def test_half_of_a_kept_copy_has_no_link(self):
        for missing, remove in [
            ("files", "caches.delete('simulator')"),
            (
                "service worker",
                "navigator.serviceWorker.getRegistration().then((found) => found.unregister())",
            ),
        ]:
            with self.subTest(missing=missing):
                self.open_simulator()
                self.wait_until_kept()
                self.assertTrue(self.page.evaluate(remove))
                self.let_files_hang(*ALL_FILES)
                self.page.clock.install()

                self.page.reload(wait_until="commit")
                self.let_time_pass(60)

                expect(self.kept_copy_link).to_be_hidden()
                self.use_page(self.context.new_page())

    def test_a_hard_reload_of_the_kept_copy_opens_the_normal_page(self):
        self.open_simulator()
        self.wait_until_kept()
        self.server.problem = "busy"
        self.reopen_simulator()
        expect(self.kept_copy_warning).to_be_visible()
        self.server.problem = None
        self.pattern_file.write_text(OTHER_PATTERN, encoding="utf-8")

        self.reload_without_service_worker()

        self.page.wait_for_url(self.site + "simulator/")
        expect(self.editor).to_have_value(OTHER_PATTERN, timeout=START_TIMEOUT)
        expect(self.kept_copy_warning).to_be_hidden()

    def test_the_host_has_only_the_normal_page_at_every_address_of_the_kept_copy(self):
        self.open_page(self.new_folder())
        for address in ["", "simulator/", "engine/limits.py"]:
            with self.subTest(address=address):
                # Not in the browser, so without a service worker.
                host = f"http://127.0.0.1:{self.server.server_port}/simulator/"
                with urllib.request.urlopen(f"{host}kept/{address}") as answer:
                    self.assertEqual(answer.url, host)

    def test_a_stuck_pattern_starts_python_again_after_the_network_goes_off(self):
        self.open_simulator()
        self.wait_until_kept()
        self.turn_network_off()

        self.make_python_stuck()

        self.expect_strip([GREEN] * 8)


if __name__ == "__main__":
    unittest.main()
