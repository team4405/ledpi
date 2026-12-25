"""Tests for the simulator. They click and type in a real browser."""

import tempfile
import threading
import time
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from engine import Engine, load_season, pattern_path
from tests.seasons import write_season

REPO = Path(__file__).parents[1]

# Starting Python takes a few seconds, and longer on a slow computer.
START_TIMEOUT = 30_000

# Most tests use this small season, so students can change the real one freely.
LAYOUT = [("ring", 3), ("side", 5)]
PATTERN = """\
COLOR = (0, 255, 0)


def draw(strip, alliance, time):
    strip["ring"].fill(COLOR)
    strip["side"].fill(COLOR)
"""
GREEN = (0, 255, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)


class SiteHandler(SimpleHTTPRequestHandler):
    """Serves the repo as plain files, with the season from another folder."""

    def __init__(self, *args, season, **options):
        self.season = season
        super().__init__(*args, directory=REPO, **options)

    def translate_path(self, path):
        if path.startswith("/season/"):
            return str(self.season / path.removeprefix("/season/"))
        return super().translate_path(path)

    def log_message(self, *args):
        pass


class SimulatorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        context = self.browser.new_context()
        self.addCleanup(context.close)
        self.requests = []
        context.on("request", lambda request: self.requests.append(request.url))
        self.page = context.new_page()
        self.editor = self.page.get_by_label("Pattern for AIMING")
        self.message = self.page.get_by_role("status")

    def open_simulator(self, pattern=PATTERN):
        """Open the simulator with the small season."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        write_season(folder.name, LAYOUT, {"AIMING": pattern})
        self.open_page(Path(folder.name))
        expect(self.editor).to_be_enabled(timeout=START_TIMEOUT)

    def open_page(self, season):
        """Serve the simulator with this season, and open it."""
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SiteHandler, season=season))
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(server.shutdown)
        self.site = f"http://127.0.0.1:{server.server_port}/"
        self.page.goto(self.site + "simulator/")

    def strip(self):
        """The color of every LED in the drawing, in order."""
        found = self.page.locator(".led").evaluate_all(
            "leds => leds.map(led => getComputedStyle(led).backgroundColor)"
        )
        return [tuple(map(int, color[4:-1].split(","))) for color in found]

    def expect_strip(self, colors, timeout=5):
        """Wait for the drawing to show these colors."""
        deadline = time.monotonic() + timeout
        while self.strip() != colors and time.monotonic() < deadline:
            self.page.wait_for_timeout(50)
        self.assertEqual(self.strip(), colors)

    def edit(self, old, new):
        """Change part of the pattern in the editor, as a student would."""
        source = self.editor.input_value()
        self.assertIn(old, source)
        self.editor.fill(source.replace(old, new))

    def test_it_runs_the_real_season_and_engine_files(self):
        season = REPO / "season"
        engine = Engine(load_season(season))
        mode = engine.season.modes[0]
        # Stop the page's clock, so a moving pattern can be compared too.
        self.page.add_init_script("performance.now = () => 2500")

        self.open_page(season)

        editor = self.page.get_by_label(f"Pattern for {mode}")
        expect(editor).to_be_enabled(timeout=START_TIMEOUT)
        source = pattern_path(season, mode).read_text(encoding="utf-8")
        expect(editor).to_have_value(source)
        frame = engine.draw(mode=mode, alliance=None, connected=True, time=2.5)
        self.expect_strip(frame.colors)

    def test_everything_comes_from_its_own_site(self):
        self.open_simulator()

        python = self.site + "simulator/vendor/pyodide/pyodide.asm.wasm"
        self.assertIn(python, self.requests)
        elsewhere = [url for url in self.requests if not url.startswith(self.site)]
        self.assertEqual([url for url in elsewhere if not url.startswith("data:")], [])

    def test_editing_a_color_changes_the_strip_without_reloading(self):
        self.open_simulator()
        self.expect_strip([GREEN] * 8)
        self.page.evaluate("window.notReloaded = true")

        self.edit("(0, 255, 0)", "(255, 0, 0)")

        self.expect_strip([RED] * 8)
        self.assertTrue(self.page.evaluate("window.notReloaded"))

    def test_a_pattern_can_move(self):
        self.open_simulator()

        self.edit('strip["ring"].fill(COLOR)', 'strip["ring"].fill((time * 50 % 256, 0, 0))')

        self.page.wait_for_function(
            """() => {
                window.seen ??= new Set();
                const led = document.querySelector(".led");
                window.seen.add(getComputedStyle(led).backgroundColor);
                return window.seen.size > 5;
            }""",
            timeout=5000,
        )

    def test_a_mistake_shows_a_message_and_fixing_it_brings_the_pattern_back(self):
        self.open_simulator()
        self.expect_strip([GREEN] * 8)

        self.edit('strip["side"].fill(COLOR)', 'strip["side"].fill(COLOUR)')

        expect(self.message).to_contain_text("There is a mistake in your pattern.")
        expect(self.message).to_contain_text("line 6")
        expect(self.message).to_contain_text("name 'COLOUR' is not defined")
        self.expect_strip([GREEN] * 8)

        self.edit("COLOUR", "(0, 0, 255)")

        self.expect_strip([GREEN] * 3 + [BLUE] * 5)
        expect(self.message).to_be_empty()

    def test_code_that_python_cannot_read_shows_a_message(self):
        self.open_simulator()

        self.edit("(0, 255, 0)", "(0, 255, 0")

        expect(self.message).to_contain_text("There is a mistake in your pattern.")
        expect(self.message).to_contain_text("SyntaxError")

    def test_a_mistake_already_in_the_file_can_be_fixed_on_the_page(self):
        broken = PATTERN.replace("(0, 255, 0)", "(0, 255, 0")

        self.open_simulator(pattern=broken)

        expect(self.editor).to_have_value(broken)
        expect(self.message).to_contain_text("There is a mistake in your pattern.")
        expect(self.message).to_contain_text("SyntaxError")

        self.edit("(0, 255, 0", "(0, 255, 0)")

        self.expect_strip([GREEN] * 8)
        expect(self.message).to_be_empty()

    def test_a_pattern_cannot_stop_the_page_by_exiting(self):
        self.open_simulator()

        self.edit('strip["ring"].fill(COLOR)', "exit()")

        expect(self.message).to_contain_text("There is a mistake in your pattern.")

        self.edit("exit()", 'strip["ring"].fill((255, 0, 0))')

        self.expect_strip([RED] * 3 + [GREEN] * 5)

    def test_a_pattern_that_crashes_python_shows_a_message_and_can_be_fixed(self):
        self.open_simulator()
        good = 'strip["ring"].fill(COLOR)'
        endless_sort = "again = lambda item: sorted([1], key=again); again(1)"
        for crash in [endless_sort, "import os; os._exit(1)"]:
            with self.subTest(crash=crash):
                self.expect_strip([GREEN] * 8, timeout=START_TIMEOUT / 1000)

                self.edit(good, crash)

                expect(self.message).to_contain_text("Your pattern made Python stop.")
                expect(self.editor).to_have_value(PATTERN.replace(good, crash))
                self.edit(crash, 'strip["ring"].fill((255, 0, 0))')
                self.expect_strip([RED] * 3 + [GREEN] * 5, timeout=START_TIMEOUT / 1000)
                expect(self.message).to_be_empty()
                self.edit("(255, 0, 0)", "COLOR")

    def test_a_loop_that_never_ends_shows_a_message_and_can_be_fixed(self):
        self.open_simulator()
        self.expect_strip([GREEN] * 8)

        self.edit('strip["ring"].fill(COLOR)', 'while True: strip["ring"].fill(COLOR)')

        expect(self.message).to_contain_text("Your pattern took too long.", timeout=15_000)
        self.expect_strip([GREEN] * 8)

        self.edit("while True: ", "")
        self.edit("(0, 255, 0)", "(255, 0, 0)")

        expect(self.message).to_be_empty(timeout=START_TIMEOUT)
        self.expect_strip([RED] * 8)

    def test_a_missing_file_shows_a_message(self):
        self.page.context.route("**/engine/engine.py", lambda route: route.fulfill(status=404))

        self.open_page(REPO / "season")

        expect(self.message).to_contain_text(
            "engine/engine.py could not be loaded", timeout=START_TIMEOUT
        )


if __name__ == "__main__":
    unittest.main()
