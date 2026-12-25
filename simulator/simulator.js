// The page: the controls, an editor for the mode's pattern, and a drawing of the strip.

import { showCurrentIn } from "./current.js";
import { startPython } from "./python.js";
import { drawStrip } from "./strip.js";

// Wait for a short stop in typing, so half-typed code doesn't show a mistake.
const TYPING_PAUSE_MS = 300;

// What each choice under "Show" changes in the request. Without a source, the
// pattern doesn't run.
const SHOWS = {
  pattern: {},
  disconnected: { source: null, connected: false },
  unknown: { source: null, mode: "NOT_IN_THE_MODE_LIST" },
  "section-test": { source: null, sectionTest: true },
};

const modes = document.querySelector("#modes");
const alliances = document.querySelector("#alliances");
const shows = document.querySelector("#shows");
const editor = document.querySelector("#editor");
const editorLabel = document.querySelector("#editor-label");
const drawing = document.querySelector("#strip");
const current = document.querySelector("#current");
const limitMessage = document.querySelector("#limit-message");
const brightnessNote = document.querySelector("#brightness-note");
const message = document.querySelector("#message");
const messageText = document.querySelector("#message-text");
const messageDetails = document.querySelector("#message-details");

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

function showMistake({ title, details }) {
  showMessage(
    `${title} The strip shows the alliance color. ` +
      "Fix the pattern, or pick another mode and come back to try again.",
    details,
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

const chosen = (group) => group.querySelector("input:checked").value;

const nextFrame = () => new Promise(requestAnimationFrame);

async function run() {
  let python = await startPython();
  const { patterns, layout, limits } = python.setup;
  const paint = drawStrip(drawing, layout);
  const showCurrent = showCurrentIn(current, limitMessage, limits.amps);
  // The LEDs keep the engine's colors. Only the finished drawing is brightened.
  drawing.style.filter = `brightness(${1 / limits.brightness})`;
  brightnessNote.textContent =
    `No LED goes over ${Math.round(100 * limits.brightness)}% brightness. ` +
    "The drawing is brighter than that, so its colors are easy to see.";
  buildModes(patterns);

  // Each mode's pattern as the student has it now.
  const drafts = new Map(patterns.map(({ mode, source }) => [mode, source]));
  let mode;
  let source; // The code to run. It follows the editor after a pause in typing.
  let typing;
  const openPattern = () => {
    clearTimeout(typing);
    mode = chosen(modes);
    source = drafts.get(mode);
    editorLabel.textContent = `Pattern for ${mode}`;
    editor.value = source;
  };
  openPattern();
  modes.addEventListener("change", openPattern);
  editor.disabled = false;
  editor.addEventListener("input", () => {
    drafts.set(mode, editor.value);
    clearTimeout(typing);
    typing = setTimeout(() => {
      source = editor.value;
    }, TYPING_PAUSE_MS);
  });
  showMessage("");

  let mistake; // The last crash. The engine reports each one only once.
  for (;;) {
    await nextFrame();
    const choice = {
      mode,
      source,
      alliance: chosen(alliances) || null,
      connected: true,
      sectionTest: false,
      ...SHOWS[chosen(shows)],
    };
    const answer = await python.draw({ ...choice, time: performance.now() / 1000 });

    if (answer.stopped) showCurrent(); // The old numbers aren't true any more.
    if (answer.stopped && choice.source === null) {
      showMessage("Python stopped. Starting it again."); // No pattern was running.
      python = await startPython();
      continue;
    }
    if (answer.stopped) {
      mistake = explainStop(choice.mode, answer);
      showMistake(mistake);
      python = await startPython();
      await python.giveUp(choice.mode, choice.source);
      continue;
    }

    paint(answer.colors);
    showCurrent(answer, JSON.stringify([choice, answer.fallback]));
    if (answer.error) mistake = readMistake(answer.error);
    if (answer.fallback) showMistake(mistake);
    else showMessage("");
  }
}

try {
  await run();
} catch (error) {
  const advice = editor.disabled
    ? "Reload the page to try again."
    : "Copy your pattern somewhere safe, then reload the page.";
  showMessage(`The simulator stopped working. ${advice}`, error.message);
}
