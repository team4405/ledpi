// The page: an editor for one pattern, and a drawing of the strip.

import { startPython } from "./python.js";

// Wait for a short stop in typing, so half-typed code doesn't show a mistake.
const TYPING_PAUSE_MS = 300;

const STOPPED_MESSAGES = {
  stuck: "Your pattern took too long. Look for a loop that never ends, such as while True.",
  crashed: "Your pattern made Python stop. Look for a function that keeps calling itself.",
};

const editor = document.querySelector("#editor");
const editorLabel = document.querySelector("#editor-label");
const strip = document.querySelector("#strip");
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

/** Draw a dark LED for every LED in the layout. Return them grouped by section. */
function buildStrip(layout) {
  const sections = layout.map(({ name, leds }) => {
    const row = document.createElement("div");
    row.className = "section";
    row.setAttribute("role", "img");
    row.setAttribute("aria-label", `${name}, ${leds} LEDs, all dark`);
    const lights = Array.from({ length: leds }, () => {
      const light = document.createElement("span");
      light.className = "led";
      return light;
    });
    row.append(...lights);

    const title = document.createElement("h3");
    title.textContent = name;
    strip.append(title, row);
    return { name, row, lights };
  });
  return sections;
}

function paintStrip(sections, colors) {
  let first = 0;
  for (const { name, row, lights } of sections) {
    const shown = colors
      .slice(first, first + lights.length)
      .map(([red, green, blue]) => `rgb(${red}, ${green}, ${blue})`);
    lights.forEach((light, index) => {
      light.style.backgroundColor = shown[index];
    });
    const summary = new Set(shown).size === 1 ? `all ${shown[0]}` : "more than one color";
    row.setAttribute("aria-label", `${name}, ${lights.length} LEDs, ${summary}`);
    first += lights.length;
  }
}

const nextFrame = () => new Promise(requestAnimationFrame);

async function run() {
  let python = await startPython();
  const { mode, layout } = python.setup;
  const sections = buildStrip(layout);

  let source = python.setup.source;
  let typing;
  editorLabel.textContent = `Pattern for ${mode}`;
  editor.value = source;
  editor.disabled = false;
  editor.addEventListener("input", () => {
    clearTimeout(typing);
    typing = setTimeout(() => {
      source = editor.value;
    }, TYPING_PAUSE_MS);
  });
  showMessage("");

  let broken = null; // The last code that failed. Don't run it again until it changes.
  for (;;) {
    await nextFrame();
    if (source === broken) continue;

    const current = source;
    const time = performance.now() / 1000;
    const answer = await python.draw({
      mode,
      source: current,
      alliance: null,
      connected: true,
      time,
    });

    if (answer.colors) {
      broken = null;
      paintStrip(sections, answer.colors);
      showMessage("");
    } else if (answer.stopped) {
      broken = current;
      showMessage(STOPPED_MESSAGES[answer.stopped]);
      python = await startPython();
    } else {
      broken = current;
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
