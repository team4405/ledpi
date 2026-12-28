// The page: the controls, and a drawing of the strip that follows them and the editor.

import { CAN_COPY, startCopyButton } from "./copy.js";
import { showCurrentIn } from "./current.js";
import { startEditor } from "./editor.js";
import { ON_LAPTOP, followFiles } from "./laptop.js";
import { IS_KEPT_COPY, keepForOffline } from "./offline.js";
import { startPython } from "./python.js";
import { pageOnGitHub } from "./repo.js";
import { drawStrip } from "./strip.js";

// What each choice under "Show" changes in the request. Without a source, the
// pattern doesn't run.
const SHOWS = {
  pattern: {},
  disconnected: { source: null, connected: false },
  // The check refuses a mode with spaces in its name, so no safe season has this one.
  unknown: { source: null, mode: "not in the mode list" },
  "section-test": { source: null, sectionTest: true },
};

const RESTARTING = "Python stopped. Starting it again.";

const modes = document.querySelector("#modes");
const alliances = document.querySelector("#alliances");
const shows = document.querySelector("#shows");
const editor = document.querySelector("#editor");
const drawing = document.querySelector("#strip");
const current = document.querySelector("#current");
const limitMessage = document.querySelector("#limit-message");
const brightnessNote = document.querySelector("#brightness-note");
const message = document.querySelector("#message");
const filesWarning = document.querySelector("#files-warning");
const offlineNote = document.querySelector("#offline-note");
const messageText = document.querySelector("#message-text");
const messageDetails = document.querySelector("#message-details");
const mistakeArea = document.querySelector("#mistake");

function showMessage(text, details = "") {
  // Screen readers read this area when it changes, so change it only when needed.
  if (messageText.textContent === text && messageDetails.textContent === details) return;
  messageText.textContent = text;
  messageDetails.textContent = details;
  messageDetails.hidden = details === "";
  message.classList.toggle("mistake", text !== "");
}

/** Put the engine's message in two parts. Its first line says which pattern and line. */
function readMistake(error) {
  const [title, ...details] = error.split("\n");
  return { title, details: details.join("\n") };
}

/** Explain why Python itself stopped. The engine can't, because it stopped too. */
function explainStop(mode, { stopped, reason }) {
  if (stopped === "stuck") {
    return {
      title: `The ${mode} pattern took too long.`,
      details: "Look for a loop that never ends, such as while True.",
    };
  }
  return {
    title: `The ${mode} pattern made Python stop.`,
    details: /call stack|recursion/i.test(reason)
      ? "Look for a function that keeps calling itself."
      : reason,
  };
}

/** Show a mistake in the pattern, right under the editor. Without one, clear that place. */
function showMistake(mistake) {
  const parts = mistake
    ? [
        ["p", mistake.title],
        ["pre", mistake.details],
        [
          "p",
          "The strip shows the alliance color. " +
            "Fix the pattern, or pick another mode and come back to try again.",
        ],
      ].filter(([, text]) => text)
    : [];
  // Screen readers read this area too, so change it only when needed.
  if (mistakeArea.textContent === parts.map(([, text]) => text).join("")) return;
  mistakeArea.replaceChildren(
    ...parts.map(([tag, text]) => {
      const part = document.createElement(tag);
      part.textContent = text;
      return part;
    }),
  );
}

/** Add one control for each mode, and pick the first. */
function buildModes(patterns) {
  patterns.forEach(({ mode }, index) => {
    const control = document.createElement("input");
    control.type = "radio";
    control.name = "mode";
    control.value = mode;
    control.checked = index === 0;

    const label = document.createElement("label");
    label.append(control, ` ${mode}`);
    modes.append(label);
  });
}

/** Show the glossary's example for one section, with the name of this season's first section. */
function showSectionExample([{ name }]) {
  const example = document.querySelector("#section-example");
  // JSON adds the quotes, and Python reads them the same way, even if the name has one in it.
  example.querySelector("span").textContent = JSON.stringify(name);
  example.hidden = false;
  document.querySelector("#section-example-note").remove();
}

/** Give each example in the glossary a button that copies it, with its first spaces. */
function addCopyButtons() {
  if (!CAN_COPY) return;
  for (const example of document.querySelectorAll(".glossary pre")) {
    const name = example.closest("details").querySelector("summary > :first-child").textContent;
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Copy";
    button.setAttribute("aria-label", `Copy the ${name} example`);
    const status = document.createElement("span");
    status.setAttribute("role", "status");
    startCopyButton(button, status, () => example.textContent, "example");

    const actions = document.createElement("div");
    actions.className = "actions";
    actions.append(button, status);
    example.after(actions);
  }
}

const chosen = (group) => group.querySelector("input:checked").value;

const nextFrame = () => new Promise(requestAnimationFrame);

/** Draw the strip, all dark. Return the functions that show a frame's colors and its current. */
function buildStrip(layout, limits) {
  // The LEDs keep the engine's colors. Only the finished drawing is brightened.
  drawing.style.filter = `brightness(${1 / limits.brightness})`;
  brightnessNote.textContent =
    `No LED goes over ${Math.round(100 * limits.brightness)}% brightness. ` +
    "The drawing is brighter than that, so its colors are easy to see.";
  return {
    paint: drawStrip(drawing, layout),
    showCurrent: showCurrentIn(current, limitMessage, limits.amps),
  };
}

/** Show frames for as long as the page is open. Start Python again if a pattern stops it. */
async function showFrames(python, readEditor, { paint, showCurrent }) {
  let mistake; // The last crash. The engine reports each one only once.
  for (;;) {
    await nextFrame();
    const choice = {
      ...readEditor(),
      alliance: chosen(alliances) || null,
      connected: true,
      sectionTest: false,
      ...SHOWS[chosen(shows)],
    };
    const answer = await python.draw({ ...choice, time: performance.now() / 1000 });

    if (answer.stopped) {
      // The old frame and its numbers aren't true any more.
      paint();
      showCurrent();
    }
    if (answer.stopped && choice.source === null) {
      showMistake(); // No pattern was running.
      showMessage(RESTARTING);
      python = await startPython();
      continue;
    }
    if (answer.stopped) {
      mistake = explainStop(choice.mode, answer);
      // Another mode's pattern can be in the editor by now. This one isn't its mistake.
      if (readEditor().mode === choice.mode) showMistake(mistake);
      else showMessage(RESTARTING);
      python = await startPython();
      await python.giveUp(choice.mode, choice.source);
      continue;
    }

    paint(answer.colors);
    showCurrent(answer, JSON.stringify([choice, answer.fallback]));
    if (answer.error) mistake = readMistake(answer.error);
    showMistake(answer.fallback && mistake);
    showMessage("");
  }
}

async function run() {
  // Without its styles, the page would look broken, and it could keep a copy that isn't one
  // version. The browser itself starts this script even if they failed.
  if (!(await window.stylesLoaded)) throw new Error("simulator.css could not be loaded.");
  const python = await startPython();
  const { patterns, layout, limits, files } = python.setup;
  const strip = buildStrip(layout, limits);
  buildModes(patterns);
  showSectionExample(layout);
  const patternEditor = startEditor(patterns, modes);
  // The next frame can take a while, if Python is starting again.
  modes.addEventListener("change", () => showMistake());
  if (ON_LAPTOP) {
    followFiles(patterns.map(({ path }) => path), patternEditor.setRepoVersion).catch(() => {
      filesWarning.textContent =
        "The page stopped following the files you save. Reload the page to see them.";
    });
  } else if (!IS_KEPT_COPY) {
    keepForOffline(files).catch(() => {
      offlineNote.textContent = "This page can't be kept for use without internet in this browser.";
    });
  }
  showMessage("");
  document.querySelector("#kept-copy-note").remove();
  await showFrames(python, patternEditor.read, strip);
}

// The help has to work even if Python can't start.
addCopyButtons();
document.querySelector("#guide").href = `${pageOnGitHub("docs/first-pattern.md")}#hand-it-in`;

try {
  await run();
} catch (error) {
  const advice = editor.disabled
    ? "Reload the page to try again."
    : "Download your pattern to be safe, then reload the page.";
  showMistake();
  showMessage(`The simulator stopped working. ${advice}`, error.message);
}
