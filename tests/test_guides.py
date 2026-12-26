"""Tests for the guides in docs/. They follow the steps with the code that each guide shows."""

import re
import shlex
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

from playwright.sync_api import expect

from tests.git_tools import find_git, run_git
from tests.java_tools import compile_java, find_java, skip
from tests.season_commands import SeasonCommandTest
from tests.seasons import write_season
from tests.simulator_page import BLUE, SimulatorPageTest
from tests.test_java import STARTER_MODES

REPO = Path(__file__).parents[1]
DOCS = REPO / "docs"
NAMES_STARTER = r"team4405/ledpi(?![\w.-])"  # Not team4405/ledpi-2027.
GUIDES = ["first-pattern.md", "add-a-mode.md", "start-a-season-repo.md", "end-of-season.md"]


def read(path):
    return path.read_text(encoding="utf-8")


def skip_in_a_season_repo(test):
    """Skip a test that follows a guide with the starter's own files. A season changes them."""
    if not re.search(NAMES_STARTER, read(REPO / "simulator" / "repo.js")):
        test.skipTest("The starter tests this guide.")


def find_rows(guide, heading):
    """Return the rows of the first table under this heading. Each row is a list of its cells."""
    text = read(DOCS / guide).partition(f"\n## {heading}\n")[2].partition("\n## ")[0]
    table = re.search(r"(?:^ *\|.*\n)+", text, re.MULTILINE)[0].splitlines()
    return [[cell.strip() for cell in row.strip().strip("|").split("|")] for row in table[2:]]


def find_code(guide, words):
    """Return the first block of code after these words in a guide, as a person would copy it."""
    text = read(DOCS / guide).partition(words)[2]
    if not text:
        raise AssertionError(f"{guide} doesn't say: {words}")
    return find_blocks(text)[0]


def find_blocks(text, language=r"\w+"):
    """Return every block of code in this language, without the spaces of the step around it."""
    blocks = re.findall(rf"^( *)```{language}\n(.*?)^\1```$", text, re.DOTALL | re.MULTILINE)
    return [re.sub(f"^{indent}", "", code, flags=re.MULTILINE) for indent, code in blocks]


def covers(path, file):
    """Say if a path in a list is this file, or a folder that has it. GitHub does the same."""
    parts = path.strip("/").split("/")
    return file.split("/")[: len(parts)] == parts


def find_places(path):
    """Return the name that GitHub gives to each heading, for links such as deploy.md#warnings."""
    text = re.sub(r"^ *```.*?^ *```", "", read(path), flags=re.DOTALL | re.MULTILINE)
    headings = re.findall(r"^#+ (.+)", text, re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


class LinkTest(unittest.TestCase):
    def test_every_link_in_the_docs_goes_to_a_file_and_a_heading_that_exist(self):
        for path in [REPO / "README.md", REPO / "CONTEXT.md", *DOCS.rglob("*.md")]:
            for link in re.findall(r"\]\(([^)\s]+)\)", read(path)):
                if link.startswith("https://"):
                    continue
                with self.subTest(file=path.name, link=link):
                    file, _, heading = link.partition("#")
                    target = path.parent / file if file else path
                    self.assertTrue(target.exists())
                    if heading:
                        self.assertIn(heading, find_places(target))

    def test_the_readme_and_the_list_of_docs_link_to_each_guide(self):
        for guide in GUIDES:
            with self.subTest(guide=guide):
                self.assertIn(f"]({guide})", read(DOCS / "README.md"))
                self.assertIn(f"](docs/{guide}", read(REPO / "README.md"))


class FirstPatternTest(SimulatorPageTest):
    """Follows the first guide in a real browser, up to the page on GitHub."""

    def test_the_pattern_in_the_guide_works_and_the_messages_are_the_real_ones(self):
        guide = read(DOCS / "first-pattern.md")
        self.open_simulator()  # The small season has the starter's TELEOP pattern.
        self.choose("TELEOP")
        self.choose("Blue")
        self.expect_strip([BLUE] * 8)
        self.editor = self.page.get_by_label("Pattern for TELEOP")

        self.editor.fill("")
        expect(self.message).to_contain_text("mistake", timeout=5000)
        self.editor.fill(find_code("first-pattern.md", "Copy this into the empty box"))

        self.page.wait_for_function(  # The ring has 3 LEDs, and it fades.
            "color => getComputedStyle(document.querySelector('.led')).backgroundColor !== color",
            arg="rgb(0, 0, 127)",
            timeout=5000,
        )
        self.assertEqual(self.strip()[3:], [BLUE] * 5)
        expect(self.message).to_be_empty()

        self.edit("time)\n", "time\n")  # Only the last line ends like this.

        for quote in [
            "The TELEOP pattern has a mistake on line 8 of teleop.py.",
            "A bracket on this line is never closed.",
        ]:
            self.assertIn(f"`{quote}`", guide)
            expect(self.message).to_contain_text(quote, timeout=5000)
        self.expect_strip([BLUE] * 8)
        self.edit("time\n", "time)\n")
        expect(self.message).to_be_empty(timeout=5000)

        link = self.page.get_by_role("link", name="on GitHub").inner_text()
        self.assertIn(f"**{link}**", guide)


def add_mode(season):
    """Do what the guide "Add a mode" says with the files in season/."""
    guide = "add-a-mode.md"
    pattern = find_code(guide, "Make the file `season/patterns/climbing.py`")
    (season / "patterns" / "climbing.py").write_text(pattern, encoding="utf-8")
    before, end, after = read(season / "modes.py").rpartition("]")
    line = find_code(guide, "Open `season/modes.py`")
    (season / "modes.py").write_text(before + line + end + after, encoding="utf-8")


class AddAModeTest(SeasonCommandTest):
    """Follows the guide "Add a mode" with a small season, and then with the example Java file."""

    def setUp(self):
        super().setUp()
        place = {"start": (0, 0), "end": (9, 0)}
        layout = [{"name": name, "leds": 9, **place} for name in ["ring", "left", "right"]]
        pattern = "def draw(strip, alliance, time):\n    strip.fill(alliance.color)\n"
        write_season(self.season, layout, {"AUTO": pattern})
        (self.season / "modes.py").write_text('MODES = [\n    "AUTO",\n]\n', encoding="utf-8")

    def test_the_new_mode_passes_the_check(self):
        guide = read(DOCS / "add-a-mode.md")
        add_mode(self.season)

        text = self.make_java()

        self.assertIn("  CLIMBING", read(self.java_file))
        self.assertIn("java/leds/LedMode.java now matches season/modes.py.", text)
        self.assertIn("`java/leds/LedMode.java now matches season/modes.py.", guide)
        code, text = self.run_command("check.py")
        self.assertEqual(code, 0, text)
        self.assertIn("`The season is safe to use.", guide)
        self.assertIn("The season is safe to use. It has 0 warnings.", text)

    def test_the_robot_code_in_the_guide_picks_the_new_mode(self):
        skip_in_a_season_repo(self)
        guide = "add-a-mode.md"
        java = find_java(self, oldest=17)
        add_mode(self.season)
        starter_modes = "".join(f'    "{mode}",\n' for mode in STARTER_MODES if mode != "AUTO")
        modes = read(self.season / "modes.py").replace("]", f"{starter_modes}]")
        (self.season / "modes.py").write_text(modes, encoding="utf-8")
        self.make_java()

        pretend = REPO / "tests" / "pretend_wpilib"
        shutil.copytree(pretend, self.repo / "robot")
        robot = self.repo / "robot" / "runner" / "RunLeds.java"
        call = find_code(guide, "In `Robot.java`, give `update` the new value.")
        robot.write_text(
            read(robot).replace(
                "leds.update(aiming, ready);",
                "boolean isAiming = aiming, isReady = ready, isClimbing = aiming;\n" + call,
            ),
            encoding="utf-8",
        )
        leds = read(REPO / "java" / "leds" / "Leds.java")
        for old, words in [
            (r"public void update\(.*?\n  }\n", "Change the method `update`"),
            (r"private LedMode pickMode\(.*?\n", "Change the first line of `pickMode`"),
            (r"(?=if \(isReady\))", "Add these lines to `pickMode`"),
        ]:
            leds, count = re.subn(old, find_code(guide, words), leds, flags=re.DOTALL)
            self.assertEqual(count, 1, old)
        (self.repo / "robot" / "Leds.java").write_text(leds, encoding="utf-8")
        classes = self.repo / "classes"
        files = [self.java_file, *(self.repo / "robot").rglob("*.java")]
        compile_java(self, java, files, classes)

        done = subprocess.run(
            [java / "java", "-cp", classes, "runner.RunLeds"],
            input="0 false false 12.8 none true true\n1 false false 12.8 none false true\n",
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(re.findall("/LEDs/mode=(\\w+)", done.stdout), ["CLIMBING", "READY"])


class StartASeasonRepoTest(SeasonCommandTest):
    """Follows the guide "Start a season repo" with a copy of the whole repo."""

    def setUp(self):
        skip_in_a_season_repo(self)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name) / "ledpi-2027"
        unused = shutil.ignore_patterns(".git", ".venv*", ".wpilib*", "__pycache__", "vendor")
        shutil.copytree(REPO, self.repo, ignore=unused)
        self.season = self.repo / "season"
        self.java_file = self.repo / "java" / "leds" / "LedMode.java"

    def change_names(self):
        """Put the season repo's name in each place that the guide lists."""
        for file, old, new in find_rows("start-a-season-repo.md", "Put in the new name"):
            path = self.repo / file.strip("`")
            old, new = old.strip("`"), new.strip("`")
            with self.subTest(file=file, old=old):
                self.assertIn(old, read(path))
                path.write_text(read(path).replace(old, new), encoding="utf-8")

    def test_a_season_made_with_the_guide_passes_the_check(self):
        self.change_names()
        add_mode(self.season)
        layout = self.season / "layout.py"
        sections = find_code("start-a-season-repo.md", "Open `season/layout.py`")
        before = read(layout).partition("LAYOUT = [")[0]
        layout.write_text(before + sections, encoding="utf-8")
        self.make_java()

        code, text = self.run_command("check.py")

        self.assertEqual(code, 0, text)
        self.assertIn("The season is safe to use.", text)

    def test_nothing_but_the_guides_still_names_the_starter(self):
        self.change_names()

        # The guides about seasons name both repos, and so does this test.
        both = {"start-a-season-repo.md", "end-of-season.md", "test_guides.py"}
        for path in self.repo.rglob("*"):
            if path.is_file() and path.name not in both:
                with self.subTest(file=path.relative_to(self.repo).as_posix()):
                    text = path.read_text(encoding="utf-8", errors="replace")
                    self.assertIsNone(re.search(rf"{NAMES_STARTER}|(?<![\w-])ledpi-main", text))
        self.assertTrue(read(self.repo / "README.md").startswith("# LED Pi 2027\n"))
        self.assertNotIn("This repo is the starter", read(self.repo / "CONTEXT.md"))

    def test_the_right_people_approve_each_file(self):
        code = find_code("start-a-season-repo.md", "Make the file `.github/CODEOWNERS`")
        lines = [line.split() for line in code.splitlines() if not line.startswith("#")]
        for file, person in [
            ("season/patterns/ready.py", "@STUDENT-LEAD"),
            ("season/layout.py", "@STUDENT-LEAD"),
            ("season/modes.py", "@SOFTWARE-MENTOR"),
            ("season/settings.py", "@SOFTWARE-MENTOR"),
            ("engine/limits.py", "@SOFTWARE-MENTOR"),
            ("deploy.py", "@SOFTWARE-MENTOR"),
            ("java/leds/LedMode.java", "@SOFTWARE-MENTOR"),
            (".github/CODEOWNERS", "@SOFTWARE-MENTOR"),
        ]:
            with self.subTest(file=file):
                self.assertTrue((REPO / file).exists() or file.startswith(".github"))
                # On GitHub, the last line that fits a file counts.
                fits = [names for path, *names in lines if path == "*" or covers(path, file)]
                self.assertEqual(fits[-1][0], person)
                self.assertEqual("@STUDENT-LEAD" in fits[-1], person == "@STUDENT-LEAD")


class EndOfSeasonTest(unittest.TestCase):
    """Follows the guide "End of the season" with its own Git commands, but without GitHub."""

    def setUp(self):
        skip_in_a_season_repo(self)
        find_git(self)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()

    def git(self, folder, command):
        """Run one line that starts with "git", and return what it says."""
        program, *arguments = shlex.split(command)
        self.assertEqual(program, "git")
        return run_git(folder, *arguments, settings_file=self.folder / "settings")

    def make_repo(self, name):
        """Make a small repo and its copy on GitHub. It has the starter's engine and season."""
        hosted = self.folder / "github" / f"{name}.git"
        self.git(self.folder, f"git init --quiet --bare --initial-branch=main '{hosted.as_posix()}'")
        self.git(self.folder, f"git clone --quiet https://github.com/team4405/{name}.git")
        for part in ["engine", "season"]:
            no_cache = shutil.ignore_patterns("__pycache__")
            shutil.copytree(REPO / part, self.folder / name / part, ignore=no_cache)
        self.commit(name, "First commit")
        return self.folder / name

    def commit(self, name, message):
        for command in ["git add --all", f"git commit --quiet -m '{message}'", "git push --quiet"]:
            self.git(self.folder / name, command)

    def test_a_fix_gets_back_to_the_starter_without_the_rest_of_the_season(self):
        github = (self.folder / "github").as_posix()
        (self.folder / "settings").write_text(
            f'[url "{github}/"]\n    insteadOf = https://github.com/team4405/\n', encoding="utf-8"
        )
        starter = self.make_repo("ledpi")
        season = self.make_repo("ledpi-2027")
        for file, line in [("engine/strip.py", "# A fix.\n"), ("season/modes.py", "# A game.\n")]:
            with open(season / file, "a", encoding="utf-8") as text:
                text.write(line)
        self.commit("ledpi-2027", "Fix the strip in our season")

        first, second = [
            "".join(find_blocks(text, "sh")).splitlines()
            for text in read(DOCS / "end-of-season.md").split("## Copy the fixes")
        ]
        answer = ""
        for command in first:
            answer = self.git(season, command.replace("ID", answer))
        self.assertEqual(answer.splitlines(), ["M\tengine/strip.py", "M\tseason/modes.py"])
        for command in second:
            self.git(starter, command)

        changed = self.git(starter, "git diff --name-only main origin/fixes-from-2027")
        self.assertEqual(changed.splitlines(), ["engine/strip.py"])
        self.assertTrue(read(starter / "engine" / "strip.py").endswith("# A fix.\n"))

    def test_the_list_gives_the_right_answer_for_every_file_in_the_repo(self):
        if not (REPO / ".git").exists():
            skip(self, "This copy of the repo is a download, so nobody can list its files.")
        files = run_git(REPO, "ls-files").splitlines()
        answers = {
            path: answer
            for cell, answer, _ in find_rows("end-of-season.md", "Which files go back")
            for path in re.findall("`(.+?)`", cell)
        }

        def find_answer(file):
            """The longest path that has the file counts, as the guide says."""
            paths = [path for path in answers if covers(path, file)]
            self.assertTrue(paths, f"The list has no line for {file}.")
            return answers[max(paths, key=len)]

        for file in files:
            with self.subTest(file=file):
                find_answer(file)
        for path in answers.keys() - {".github/CODEOWNERS"}:  # A mentor makes this one.
            with self.subTest(path=path):
                self.assertTrue((REPO / path).exists())
                self.assertEqual((REPO / path).is_dir(), path.endswith("/"))
        for file, answer in {
            "season/patterns/ready.py": "No",
            "java/leds/LedMode.java": "No",
            "java/leds/Leds.java": "Only a fix",
            "engine/strip.py": "Yes",
            "engine/limits.py": "Ask first",
            "simulator/editor.js": "Yes",
            "simulator/repo.js": "No",
            "docs/set-up-led-pi.md": "By hand",
            "README.md": "By hand",
            ".github/workflows/tests.yml": "Yes",
            ".github/CODEOWNERS": "No",
            "LICENSE": "No",
        }.items():
            with self.subTest(file=file):
                self.assertEqual(find_answer(file), answer)


class SimulatorSiteTest(unittest.TestCase):
    def test_the_front_page_of_the_site_opens_the_simulator(self):
        settings = tomllib.loads(read(REPO / "netlify.toml"))

        site = REPO / settings["build"]["publish"]
        self.assertTrue((site / "engine" / "engine.py").exists())  # The page needs these too.
        self.assertTrue((site / "season" / "modes.py").exists())
        (redirect,) = settings["redirects"]
        self.assertEqual(redirect["from"], "/")
        # Any other status shows the page at the front address, where it can't find its files.
        self.assertIn(redirect["status"], [301, 302])
        self.assertTrue((site / redirect["to"].strip("/") / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
