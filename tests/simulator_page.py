"""Opens the simulator in a real browser, and helps a test use it as a student would."""

import re
import tempfile
import threading
import time
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from tests.seasons import write_season

REPO = Path(__file__).parents[1]

# Starting Python takes a few seconds, and longer on a slow computer.
START_TIMEOUT = 30_000

# Most tests use this small season, so students can change the real one freely.
LAYOUT = [
    {"name": "ring", "leds": 3, "center": (50, 80), "radius": 15},
    {"name": "side", "leds": 5, "start": (0, 0), "end": (0, 100)},
]
PATTERN = """\
COLOR = (0, 255, 0)


def draw(strip, alliance, time):
    strip["ring"].fill(COLOR)
    strip["side"].fill(COLOR)
"""
OTHER_PATTERN = """\
def draw(strip, alliance, time):
    strip.fill(alliance.color)
"""

# What the strip shows. The brightness limit makes 255 into 127.
DARK = (0, 0, 0)
GREEN = (0, 127, 0)
RED = (127, 0, 0)
BLUE = (0, 0, 127)

# Takes the place of the computer's own clipboard, which the tests must not need or change.
CLIPBOARD = """
Object.defineProperty(navigator, "clipboard", {
    value: { writeText: async (text) => { window.copied = text; } },
    configurable: true,
});
"""

# Each copy waits until the test ends it.
SLOW_CLIPBOARD = """
window.copies = [];
navigator.clipboard.writeText = () => new Promise((finish, fail) => {
    copies.push({ finish, fail });
});
"""


def read_color(text):
    """Return the browser's text for a color, such as "rgb(0, 127, 0)", as three numbers."""
    return tuple(map(int, text[4:-1].split(",")))


class SiteHandler(SimpleHTTPRequestHandler):
    """Serves the repo as plain files, with the season from another folder."""

    # Public hosts send this. It makes the browser ask for every file each time.
    cache_control = "public, max-age=0, must-revalidate"

    def __init__(self, *args, season, **options):
        self.season = season
        super().__init__(*args, directory=REPO, **options)

    def translate_path(self, path):
        if path.startswith("/season/"):
            return str(self.season / path.removeprefix("/season/"))
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", self.cache_control)
        super().end_headers()

    def log_message(self, *args):
        pass


class SimulatorPageTest(unittest.TestCase):
    browser_arguments = []
    host = "127.0.0.1"
    site_handler = SiteHandler

    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(args=cls.browser_arguments)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.context = self.browser.new_context()
        self.addCleanup(self.context.close)
        self.requests = []
        self.context.on("request", lambda request: self.requests.append(request.url))
        self.use_page(self.context.new_page())

    def use_page(self, page):
        """Use this browser page from now on."""
        self.page = page
        self.editor = page.get_by_label("Pattern for AIMING")
        # Each one needs the role, so that screen readers read it when it changes.
        status = page.get_by_role("status")
        self.message = status.and_(page.locator("#message"))
        self.mistake = status.and_(page.locator("#mistake"))
        self.limit_message = status.and_(page.locator("#limit-message"))
        self.draft_warning = status.and_(page.locator("#draft-warning"))

    def open_simulator(self, pattern=PATTERN, layout=LAYOUT):
        """Open the simulator with the small season, and wait until it is ready."""
        self.open_small_season(pattern, layout)
        self.wait_until_ready()

    def wait_until_ready(self):
        expect(self.editor).to_be_enabled(timeout=START_TIMEOUT)

    def open_small_season(self, pattern, layout):
        folder = self.new_folder()
        write_season(folder, layout, {"AIMING": pattern, "TELEOP": OTHER_PATTERN})
        self.pattern_file = folder / "patterns" / "aiming.py"
        self.open_page(folder)

    def new_folder(self):
        """Make an empty folder that is deleted after the test."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Path(folder.name)

    def open_page(self, season):
        """Serve the simulator with this season, and open it."""
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(self.site_handler, season=season))
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(server.shutdown)
        self.server = server
        self.site = f"http://{self.host}:{server.server_port}/"
        self.page.goto(self.site + "simulator/")

    def reopen_simulator(self):
        """Close the page, and open it again in the same browser."""
        self.page.close()
        self.use_page(self.context.new_page())
        self.page.goto(self.site + "simulator/")
        self.wait_until_ready()

    def choose(self, name):
        """Click the control with this name, such as TELEOP or Red."""
        self.page.get_by_role("radio", name=name, exact=True).check()

    def strip(self):
        """The color of every LED in the drawing, in order."""
        found = self.page.locator(".led").evaluate_all(
            "leds => leds.map(led => getComputedStyle(led).backgroundColor)"
        )
        return [read_color(color) for color in found]

    def find_place(self, element):
        """Return the element's place on the whole page, even if the page has scrolled."""
        box = element.bounding_box()
        return {**box, "y": box["y"] + self.page.evaluate("scrollY")}

    def expect_logo(self):
        """Wait until the header shows the whole logo. Without its file, it has no size."""
        logo = self.page.get_by_role("banner").get_by_role("img", name=re.compile("."))
        expect(logo).to_be_visible()  # It has a name, but another team has another one.
        self.page.wait_for_function(
            """logo => {
                const { x, y, width, height } = logo.querySelector("use").getBBox();
                const fits = x >= 0 && y >= 0 && x + width <= 40 && y + height <= 40;
                return fits && Math.max(width, height) > 20;
            }""",
            arg=logo.element_handle(),
            timeout=5000,
        )

    def expect_places(self, places):
        """Check where the LEDs are, in the layout's own units.

        The first two places must be different, because they set the scale.
        """
        found = []
        for led in self.page.locator(".led").all():
            box = led.bounding_box()
            found.append(complex(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2))
        wanted = [complex(right, -up) for right, up in places]  # A page counts down, not up.
        self.assertEqual(len(found), len(wanted))
        scale = (found[1] - found[0]) / (wanted[1] - wanted[0])
        self.assertAlmostEqual(scale.imag, 0, delta=0.05)  # Not turned.
        self.assertGreater(scale.real, 0)  # Not upside down.
        for led, (at, want) in enumerate(zip(found, wanted)):
            distance = abs((at - found[0]) / scale - (want - wanted[0]))
            self.assertLess(distance, 1, f"LED {led} is in the wrong place.")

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

    def download(self):
        """Click Download. Return the name of the file, and what is in it."""
        with self.page.expect_download(timeout=5000) as waiting:
            self.page.get_by_role("button", name="Download").click()
        return waiting.value.suggested_filename, waiting.value.path().read_bytes()

    def delete_draft(self):
        """Go back to the repo's version, and answer yes to the question."""
        self.page.get_by_role("button", name="Go back to the repo's version").click()
        self.page.get_by_role("button", name="Delete my draft").click()

    def check_keeping_and_handing_in(self):
        """Do everything a student does with a draft of the small season's AIMING pattern."""
        red_pattern = PATTERN.replace("(0, 255, 0)", "(255, 0, 0)")
        self.edit("(0, 255, 0)", "(255, 0, 0)")
        self.reopen_simulator()
        expect(self.editor).to_have_value(red_pattern)
        self.expect_strip([RED] * 8)
        self.assertEqual(self.download(), ("aiming.py", red_pattern.encode()))
        expect(self.page.get_by_role("link", name="Open aiming.py on GitHub")).to_be_visible()

        # Python has to load again after this one.
        self.edit("def draw", "while True: pass\ndef draw")
        expect(self.mistake).to_contain_text("The AIMING pattern took too long.", timeout=15_000)
        self.expect_strip([RED] * 8, timeout=START_TIMEOUT / 1000)

        self.delete_draft()
        expect(self.editor).to_have_value(PATTERN)
        self.expect_strip([GREEN] * 8, timeout=START_TIMEOUT / 1000)
        expect(self.mistake).to_be_empty()
