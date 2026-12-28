"""Tests for the simulator. They click and type in a real browser."""

import unittest

from playwright.sync_api import expect

from engine import Engine, load_season, pattern_path
from season_check import read_mode_list
from season_check.only_simulator import NOT_IN_THE_SIMULATOR
from tests.seasons import write_season
from tests.simulator_page import (
    BLUE,
    DARK,
    GREEN,
    LAYOUT,
    OTHER_PATTERN,
    PATTERN,
    RED,
    REPO,
    START_TIMEOUT,
    SimulatorPageTest,
    read_color,
)

# Long enough to go over the current limit.
LONG_LAYOUT = [{**LAYOUT[0], "leds": 16}, {**LAYOUT[1], "leds": 110}]


class SimulatorTest(SimulatorPageTest):
    def test_it_runs_the_real_season_and_engine_files(self):
        season = REPO / "season"
        engine = Engine(load_season(season))
        # Stop the page's clock, so a moving pattern can be compared too.
        self.page.add_init_script("performance.now = () => 2500")

        self.open_page(season)

        for mode in engine.season.modes:
            self.page.get_by_role("radio", name=mode, exact=True).check(timeout=START_TIMEOUT)
            source = pattern_path(season, mode).read_text(encoding="utf-8")
            expect(self.page.get_by_label(f"Pattern for {mode}")).to_have_value(source)
            for name, alliance in [("Red", "red"), ("Blue", "blue"), ("Unknown", None)]:
                with self.subTest(mode=mode, alliance=alliance):
                    self.choose(name)

                    frame = engine.draw(mode=mode, alliance=alliance, connected=True, time=2.5)
                    self.expect_strip(frame.colors)

    def test_changing_the_mode_keeps_the_changes_to_each_pattern(self):
        self.open_simulator()
        self.edit("(0, 255, 0)", "(255, 0, 0)")

        self.choose("TELEOP")
        self.choose("Blue")

        expect(self.page.get_by_label("Pattern for TELEOP")).to_have_value(OTHER_PATTERN)
        self.expect_strip([BLUE] * 8)

        self.choose("AIMING")

        expect(self.editor).to_have_value(PATTERN.replace("(0, 255, 0)", "(255, 0, 0)"))
        self.expect_strip([RED] * 8)

    def test_a_mistake_in_one_pattern_leaves_the_other_modes_working(self):
        self.open_simulator()
        self.choose("Blue")
        self.edit("(0, 255, 0)", "(0, 255, 0")
        expect(self.mistake).to_contain_text("The AIMING pattern has a mistake")

        self.choose("TELEOP")

        expect(self.mistake).to_be_empty()
        self.expect_strip([BLUE] * 8)

        self.choose("AIMING")

        expect(self.mistake).to_contain_text("The AIMING pattern has a mistake")
        self.expect_strip([BLUE] * 8)

    def test_a_pattern_is_tried_again_only_when_the_mode_changes(self):
        self.open_simulator()
        self.choose("Blue")
        self.edit('strip["ring"].fill(COLOR)', 'if alliance.name == "red": oops')
        self.expect_strip([DARK] * 3 + [GREEN] * 5)

        self.choose("Red")
        self.expect_strip([RED] * 8)
        expect(self.mistake).to_contain_text("Python doesn't know the name 'oops'.")
        self.choose("Blue")

        # The strip on the robot does the same. It can't tell that this alliance is fine.
        self.expect_strip([BLUE] * 8)
        expect(self.mistake).to_contain_text("Python doesn't know the name 'oops'.")

        self.choose("TELEOP")
        self.choose("AIMING")

        self.expect_strip([DARK] * 3 + [GREEN] * 5)
        expect(self.mistake).to_be_empty()

    def test_the_built_in_patterns_can_be_shown(self):
        # Stop the page's clock halfway up the slow white pulse.
        self.page.add_init_script("performance.now = () => 3000")
        self.open_simulator()
        self.expect_strip([GREEN] * 8)

        self.choose("Robot disconnected")
        self.expect_strip([(70, 70, 70)] * 8)

        self.choose("Unknown mode")
        purple, yellow = (64, 0, 127), (127, 100, 0)
        self.expect_strip([purple] * 4 + [yellow] * 4)

        self.choose("Section test")
        self.expect_strip([RED] * 3 + [(0, 127, 127)] * 5)

        self.choose("The mode's pattern")
        self.expect_strip([GREEN] * 8)

    def test_the_unknown_mode_is_a_name_that_no_safe_season_has(self):
        self.page.add_init_script(
            """
            const send = Worker.prototype.postMessage;
            Worker.prototype.postMessage = function (data) {
                window.askedMode = data.request.mode;
                send.call(this, data);
            };
            """
        )
        self.open_simulator()
        self.choose("Unknown mode")
        self.page.wait_for_function("window.askedMode !== 'AIMING'")

        season = self.new_folder()
        write_season(season, LAYOUT, {self.page.evaluate("window.askedMode"): PATTERN})
        _, problems = read_mode_list(season)

        self.assertIn("can't be a mode's name", "".join(problem.text for problem in problems))

    def test_a_built_in_pattern_hides_a_mistake_until_the_pattern_is_back(self):
        self.open_simulator()
        self.edit("(0, 255, 0)", "(0, 255)")
        mistake = "The AIMING pattern has a mistake on line 5 of aiming.py."
        expect(self.mistake).to_contain_text(mistake)

        for name in ["Robot disconnected", "Section test"]:
            with self.subTest(show=name):
                self.choose(name)
                expect(self.mistake).to_be_empty()

                self.choose("The mode's pattern")
                expect(self.mistake).to_contain_text(mistake)
                self.expect_strip([RED] * 8)

    def test_the_estimated_current_and_a_message_show_what_a_pattern_costs(self):
        self.open_simulator(layout=LONG_LAYOUT)
        current = self.page.get_by_text("Estimated current:")
        expect(current).to_have_text("Estimated current: 1.4 A")
        expect(self.limit_message).to_be_empty()

        self.edit("(0, 255, 0)", "(255, 255, 255)")

        expect(self.limit_message).to_contain_text("This pattern needs 3.90 A. The limit is 2 A.")
        expect(current).to_have_text("Estimated current: 2.0 A")
        self.expect_strip([(63, 63, 63)] * 126)

        self.edit("(255, 255, 255)", "(0, 0, 0)")

        expect(self.limit_message).to_be_empty()
        expect(current).to_have_text("Estimated current: 0.1 A")

    def test_the_limit_message_stays_while_a_moving_pattern_goes_over_and_back(self):
        self.open_simulator(layout=LONG_LAYOUT)

        self.edit('strip["side"].fill(COLOR)', "strip.pulse((255, 255, 255), time, seconds=1)")

        # The pulse needs from 0.5 A to 3.9 A, and the message gives the most.
        needs = "This pattern needs 3.90 A."
        expect(self.limit_message).to_contain_text(needs)
        for _ in range(20):  # One whole pulse.
            self.assertIn(needs, self.limit_message.text_content())
            self.page.wait_for_timeout(50)

        self.choose("TELEOP")
        expect(self.limit_message).to_be_empty()

    def test_the_limit_message_rounds_up_so_it_is_always_over_the_limit(self):
        self.open_simulator(layout=LONG_LAYOUT)

        self.edit("(0, 255, 0)", "(255, 126, 0)")  # This needs 2.004 A.

        expect(self.limit_message).to_contain_text("This pattern needs 2.01 A. The limit is 2 A.")

    def test_the_limit_message_changes_at_most_once_a_second(self):
        # White that keeps getting brighter, so the pattern always needs more.
        brighter = "strip.fill([255 - 120 / (1 + time / 10)] * 3)"
        self.open_simulator(
            pattern=f"def draw(strip, alliance, time):\n    {brighter}\n", layout=LONG_LAYOUT
        )
        expect(self.limit_message).to_contain_text("This pattern needs")

        times = self.limit_message.evaluate(
            """message => new Promise(resolve => {
                const times = [];
                new MutationObserver(() => {
                    times.push(performance.now());
                    if (times.length === 3) resolve(times);
                }).observe(message, { childList: true });
            })"""
        )

        self.assertGreater(times[1] - times[0], 900)
        self.assertGreater(times[2] - times[1], 900)

    def test_the_current_is_cleared_when_a_pattern_stops_python(self):
        self.open_simulator(layout=LONG_LAYOUT)
        self.edit("(0, 255, 0)", "(255, 255, 255)")
        expect(self.limit_message).to_contain_text("This pattern needs")
        # Python can't start again, so the page stays as it is after the stop.
        self.page.context.route("**/worker.js", lambda route: None)

        self.edit('strip["ring"].fill(COLOR)', "while True: pass")

        expect(self.mistake).to_contain_text("The AIMING pattern took too long.", timeout=15_000)
        expect(self.limit_message).to_be_empty()
        expect(self.page.locator("#current")).to_be_empty()

    def test_a_pattern_that_is_stuck_when_the_page_opens_shows_the_fallback(self):
        self.open_simulator(pattern="while True: pass")

        expect(self.mistake).to_contain_text("The AIMING pattern took too long.", timeout=15_000)
        self.expect_strip([RED] * 8, timeout=START_TIMEOUT / 1000)

    def test_the_limit_message_does_not_blame_a_pattern_for_the_fallback(self):
        self.open_simulator(pattern="oops", layout=[{**LAYOUT[1], "leds": 200}])

        expect(self.limit_message).to_contain_text("The alliance color needs 2.20 A.")
        expect(self.mistake).to_contain_text("The AIMING pattern has a mistake")

    def test_the_drawing_is_brighter_than_the_colors_it_shows(self):
        self.open_simulator()

        self.expect_strip([GREEN] * 8)
        expect(self.page.locator("#strip")).to_have_css("filter", "brightness(2)")
        expect(self.page.get_by_text("No LED goes over 50% brightness.")).to_be_visible()

    def test_the_drawing_follows_the_layout(self):
        side = {"name": "side", "leds": 3, "start": (0, 0), "end": (0, 100)}
        ring = {"name": "ring", "leds": 4, "center": (50, 80), "radius": 15}
        top, right, bottom, left = (50, 95), (65, 80), (50, 65), (35, 80)
        for name, layout, places in [
            ("first", [side, ring], [(0, 0), (0, 50), (0, 100), top, right, bottom, left]),
            ("longer", [{**side, "leds": 5}], [(0, 0), (0, 25), (0, 50), (0, 75), (0, 100)]),
            (
                "moved",
                [{**side, "end": (40, 0)}, ring],
                [(0, 0), (20, 0), (40, 0), top, right, bottom, left],
            ),
            (
                "one LED in some sections",
                [side, {**ring, "leds": 1}, {**side, "name": "dot", "leds": 1, "start": (80, 20)}],
                [(0, 0), (0, 50), (0, 100), top, (80, 20)],
            ),
        ]:
            with self.subTest(layout=name):
                self.open_simulator(pattern=OTHER_PATTERN, layout=layout)

                self.expect_places(places)
                self.expect_strip([RED] * len(places))

        with self.subTest(layout="only one LED"):
            self.open_simulator(pattern=OTHER_PATTERN, layout=[{**side, "leds": 1}])

            self.assertGreater(self.page.locator(".led").bounding_box()["width"], 5)
            self.expect_strip([RED])

    def test_a_section_without_a_place_shows_a_message(self):
        self.open_small_season(PATTERN, layout=[{"name": "side", "leds": 5}])

        expect(self.message).to_contain_text(
            "The section 'side' needs a place in season/layout.py", timeout=START_TIMEOUT
        )

    def test_a_mistake_in_the_layout_is_not_blamed_on_a_pattern(self):
        self.open_small_season(PATTERN, layout=[LAYOUT[0], LAYOUT[0]])

        expect(self.message).to_contain_text(
            "The layout has a mistake in layout.py.", timeout=START_TIMEOUT
        )
        expect(self.message).to_contain_text("Two sections are named 'ring'.")
        expect(self.message).not_to_contain_text("Traceback")

    def test_the_page_fits_a_narrow_screen(self):
        self.page.set_viewport_size({"width": 320, "height": 640})

        self.open_page(REPO / "season")

        expect(self.page.get_by_role("textbox")).to_be_enabled(timeout=START_TIMEOUT)
        for summary in self.page.locator("summary").all():
            summary.click()  # The help has to fit too.
        width = self.page.evaluate("document.documentElement.scrollWidth")
        self.assertLessEqual(width, 320)

    def test_the_controls_work_with_a_keyboard(self):
        self.open_simulator()

        self.page.keyboard.press("Tab")  # The help comes before the modes.
        self.page.keyboard.press("Tab")
        self.page.keyboard.press("ArrowRight")
        self.page.keyboard.press("Tab")
        self.page.keyboard.press("ArrowRight")

        expect(self.page.get_by_role("radio", name="TELEOP")).to_be_checked()
        expect(self.page.get_by_role("radio", name="Blue")).to_be_checked()
        self.expect_strip([BLUE] * 8)

    def test_the_check_knows_which_parts_of_python_the_simulator_does_not_have(self):
        self.open_simulator()
        code = """
import importlib, sys, warnings
warnings.simplefilter("ignore")
missing = []
for name in sorted(sys.stdlib_module_names - {"antigravity", "this"}):
    try:
        importlib.import_module(name)
    except ModuleNotFoundError as error:
        if error.name == name and not name.startswith("_"):
            missing.append(name)
    except ImportError:
        pass
" ".join(missing)
"""
        missing = self.page.evaluate(
            """async (code) => {
                const folder = new URL("vendor/pyodide/", location.href).href;
                const { loadPyodide } = await import(folder + "pyodide.mjs");
                return (await loadPyodide({ indexURL: folder })).runPython(code);
            }""",
            code,
        )

        only_windows = {"msvcrt", "nt", "winreg", "winsound"}
        self.assertEqual(set(missing.split()) - only_windows, NOT_IN_THE_SIMULATOR)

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

        self.edit('strip["ring"].fill(COLOR)', 'strip["ring"].fill((time * 50 % 255, 0, 0))')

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

        expect(self.mistake).to_contain_text(
            "The AIMING pattern has a mistake on line 6 of aiming.py."
        )
        expect(self.mistake).to_contain_text('strip["side"].fill(COLOUR)')
        expect(self.mistake).to_contain_text(
            "Python doesn't know the name 'COLOUR'. Did you mean 'COLOR'?"
        )
        expect(self.mistake).to_contain_text(
            "The strip shows the alliance color. Fix the pattern, "
            "or pick another mode and come back to try again."
        )
        expect(self.message).to_be_empty()  # The simulator itself is fine.
        self.expect_strip([RED] * 8)

        self.edit("COLOUR", "(0, 0, 255)")

        self.expect_strip([GREEN] * 3 + [BLUE] * 5)
        expect(self.mistake).to_be_empty()

    def test_code_that_python_cannot_read_shows_a_message(self):
        self.open_simulator()

        self.edit("(0, 255, 0)", "(0, 255, 0")

        expect(self.mistake).to_contain_text("The AIMING pattern has a mistake")
        expect(self.mistake).to_contain_text("A bracket on this line is never closed.")

    def test_a_mistake_already_in_the_file_can_be_fixed_on_the_page(self):
        broken = PATTERN.replace("(0, 255, 0)", "(0, 255, 0")

        self.open_simulator(pattern=broken)

        expect(self.editor).to_have_value(broken)
        expect(self.mistake).to_contain_text("The AIMING pattern has a mistake")
        expect(self.mistake).to_contain_text("A bracket on this line is never closed.")

        self.edit("(0, 255, 0", "(0, 255, 0)")

        self.expect_strip([GREEN] * 8)
        expect(self.mistake).to_be_empty()

    def test_a_pattern_cannot_stop_the_page_by_exiting(self):
        self.open_simulator()

        self.edit('strip["ring"].fill(COLOR)', "exit()")

        expect(self.mistake).to_contain_text("The AIMING pattern has a mistake")

        self.edit("exit()", 'strip["ring"].fill((255, 0, 0))')

        self.expect_strip([RED] * 3 + [GREEN] * 5)

    def test_a_pattern_that_crashes_python_shows_a_message_and_can_be_fixed(self):
        self.open_simulator()
        endless_sort = "again = lambda item: sorted([1], key=again); again(1)"
        line, color = 'strip["ring"].fill(COLOR)', "COLOR = (0, 255, 0)"
        for good, crash, reason in [
            (line, endless_sort, "Look for a function that keeps calling itself."),
            (color, f"import os; os._exit(1); {color}", "exit(1)"),
        ]:
            with self.subTest(crash=crash):
                self.expect_strip([GREEN] * 8, timeout=START_TIMEOUT / 1000)

                self.edit(good, crash)

                expect(self.mistake).to_contain_text("The AIMING pattern made Python stop.")
                expect(self.mistake).to_contain_text(reason)
                self.expect_strip([RED] * 8, timeout=START_TIMEOUT / 1000)
                expect(self.editor).to_have_value(PATTERN.replace(good, crash))
                self.edit(crash, good)
                self.expect_strip([GREEN] * 8)
                expect(self.mistake).to_be_empty()

    def test_a_loop_that_never_ends_shows_a_message_and_can_be_fixed(self):
        self.open_simulator()
        self.expect_strip([GREEN] * 8)

        self.edit('strip["ring"].fill(COLOR)', 'while True: strip["ring"].fill(COLOR)')

        expect(self.mistake).to_contain_text("The AIMING pattern took too long.", timeout=15_000)
        self.expect_strip([RED] * 8, timeout=START_TIMEOUT / 1000)

        self.choose("Blue")
        self.expect_strip([BLUE] * 8)
        self.choose("Section test")
        expect(self.mistake).to_be_empty()
        self.choose("The mode's pattern")
        self.expect_strip([BLUE] * 8)
        expect(self.mistake).to_contain_text("The AIMING pattern took too long.")

        self.edit("while True: ", "")
        self.edit("(0, 255, 0)", "(255, 0, 0)")

        expect(self.mistake).to_be_empty(timeout=START_TIMEOUT)
        self.expect_strip([RED] * 8)

    def test_the_strip_is_dark_from_a_stop_until_the_next_frame(self):
        self.lose_the_first_section_test()
        self.open_simulator()
        self.expect_strip([GREEN] * 8)

        with self.subTest("no pattern was running"):
            self.record_frames("Python stopped.")
            self.choose("Section test")
            section_test = [RED] * 3 + [(0, 127, 127)] * 5
            self.expect_strip(section_test, timeout=15 + START_TIMEOUT / 1000)
            self.assertEqual(self.recorded_frames(), [[DARK] * 8, section_test])

        self.choose("The mode's pattern")
        self.expect_strip([GREEN] * 8)

        with self.subTest("a pattern was running"):
            self.record_frames("The AIMING pattern took too long.")
            self.edit('strip["ring"].fill(COLOR)', "while True: pass")
            self.expect_strip([RED] * 8, timeout=15 + START_TIMEOUT / 1000)
            self.assertEqual(self.recorded_frames(), [[DARK] * 8, [RED] * 8])

    def record_frames(self, words):
        """Record each new frame in the drawing, from the moment a message has these words."""
        self.page.evaluate(
            """words => {
                window.recorder?.disconnect();
                window.frames = [];
                let started = false;
                window.recorder = new MutationObserver(() => {
                    started ||= ["#message", "#mistake"].some(
                        (area) => document.querySelector(area).textContent.includes(words));
                    if (!started) return;
                    const leds = [...document.querySelectorAll(".led")];
                    const frame = leds.map((led) => getComputedStyle(led).backgroundColor);
                    if (String(frame) !== String(window.frames.at(-1))) window.frames.push(frame);
                });
                window.recorder.observe(document.querySelector("main"), {
                    attributes: true, childList: true, subtree: true,
                });
            }""",
            words,
        )

    def recorded_frames(self):
        return [list(map(read_color, frame)) for frame in self.page.evaluate("window.frames")]

    def lose_the_first_section_test(self):
        """Lose the first request for the section test, so its answer never comes."""
        self.page.add_init_script(
            """
            const send = Worker.prototype.postMessage;
            Worker.prototype.postMessage = function (data) {
                if (data.request.sectionTest && !window.lost) window.lost = true;
                else send.call(this, data);
            };
            """
        )

    def test_a_long_wait_for_a_built_in_pattern_is_not_blamed_on_the_mode(self):
        self.lose_the_first_section_test()
        self.open_simulator()

        self.choose("Section test")

        expect(self.message).to_have_text("Python stopped. Starting it again.", timeout=15_000)
        self.expect_strip([RED] * 3 + [(0, 127, 127)] * 5, timeout=START_TIMEOUT / 1000)
        expect(self.message).to_be_empty()
        self.choose("The mode's pattern")
        self.expect_strip([GREEN] * 8)

    def test_a_stuck_pattern_is_not_blamed_on_the_mode_that_is_open_by_then(self):
        self.page.add_init_script(
            """
            const send = Worker.prototype.postMessage;
            Worker.prototype.postMessage = function (data) {
                window.askedSource = data.request.source;
                send.call(this, data);
            };
            """
        )
        self.open_simulator()
        self.edit("def draw", "while True: pass\ndef draw")
        self.page.wait_for_function("window.askedSource?.includes('while True')")

        self.choose("TELEOP")

        expect(self.message).to_have_text("Python stopped. Starting it again.", timeout=15_000)
        expect(self.mistake).to_be_empty()
        self.expect_strip([RED] * 8, timeout=START_TIMEOUT / 1000)
        expect(self.message).to_be_empty()
        self.choose("AIMING")
        expect(self.mistake).to_contain_text("The AIMING pattern took too long.")

    def test_a_mistake_goes_away_with_its_mode_even_while_python_starts_again(self):
        self.open_simulator()
        starts = []
        self.context.route("**/worker.js", starts.append)  # Python waits until the test goes on.
        self.edit("def draw", "while True: pass\ndef draw")
        expect(self.mistake).to_contain_text("The AIMING pattern took too long.", timeout=15_000)

        self.choose("TELEOP")

        expect(self.mistake).to_be_empty()
        self.assertEqual(self.strip(), [DARK] * 8)
        self.assertEqual(len(starts), 1)
        starts[0].continue_()
        self.expect_strip([RED] * 8, timeout=START_TIMEOUT / 1000)

    def test_a_missing_file_shows_a_message(self):
        self.page.context.route("**/engine/engine.py", lambda route: route.fulfill(status=404))

        self.open_page(REPO / "season")

        expect(self.message).to_contain_text(
            "engine/engine.py could not be loaded", timeout=START_TIMEOUT
        )


if __name__ == "__main__":
    unittest.main()
