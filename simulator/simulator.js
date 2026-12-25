// The page: the controls, an editor for the mode's pattern, and a drawing of the strip.

import { startPython } from "./python.js";
import { drawStrip } from "./strip.js";

// Wait for a short stop in typing, so half-typed code doesn't show a mistake.
const TYPING_PAUSE_MS = 300;

const STOPPED_MESSAGES = {
  stuck: "Your pattern took too long. Look for a loop that never ends, such as while True.",
  crashed: "Your pattern made Python stop. Look for a function that keeps calling itself.",
};

const modes = document.querySelector("#modes");
const alliances = document.querySelector("#alliances");
const editor = document.querySelector("#editor");
const editorLabel = document.querySelector("#editor-label");
const drawing = document.querySelector("#strip");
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
  const { patterns, layout } = python.setup;
  const paint = drawStrip(drawing, layout);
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

  let paintedMode = mode;
  let broken = null; // The last choice that failed. Don't run it again until it changes.
  for (;;) {
    await nextFrame();
    const choice = { mode, source, alliance: chosen(alliances) || null, connected: true };
    const current = JSON.stringify(choice);
    if (current === broken) continue;

    const answer = await python.draw({ ...choice, time: performance.now() / 1000 });

    if (answer.colors) {
      broken = null;
      paint(answer.colors);
      paintedMode = choice.mode;
      showMessage("");
      continue;
    }

    broken = current;
    if (paintedMode !== choice.mode) {
      paint(); // All dark. Don't go on showing another mode's colors.
      paintedMode = choice.mode;
    }
    if (answer.stopped) {
      showMessage(STOPPED_MESSAGES[answer.stopped]);
      python = await startPython();
    } else {
      showMessage(
        "There is a mistake in your pattern. The strip will change again when you fix it.",
        answer.mistake,
      );
    }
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
