// Starts Python in the background and asks it for frames.

import { findPythonWorker } from "./offline.js";

// A frame normally takes a few milliseconds. After this long, the pattern is stuck.
const STUCK_MS = 3000;

/** Wait for the next message from the worker. */
function nextMessage(worker) {
  return new Promise((resolve, reject) => {
    worker.onmessage = ({ data }) => resolve(data);
    worker.onerror = (event) => {
      reject(new Error(event.message || "Python could not be loaded."));
    };
  });
}

/** Start Python and load the engine and the season. */
export async function startPython() {
  const worker = new Worker(findPythonWorker(), { type: "module" });
  const setup = await nextMessage(worker);
  if (setup.failure) throw new Error(setup.failure);

  const ask = (call, request) => {
    const answer = nextMessage(worker);
    worker.postMessage({ call, request });
    return answer;
  };

  return {
    /**
     * What the page needs to begin: each mode with its pattern's path and
     * source, the layout, the limits, and the address of every file Python uses.
     */
    setup,
    /**
     * Ask for one frame. Wait for the answer before asking again.
     *
     * The answer is the engine's frame:
     * - colors: the color of every LED, inside the limits.
     * - amps: the estimated current for those colors.
     * - needed_amps: the same, before the current limit dimmed the frame.
     * - dimmed: true if the current limit dimmed the frame.
     * - fallback: true while the fallback shows in place of a pattern that crashed.
     * - error: the engine's message about the crash, only once for each crash.
     *
     * If the pattern stopped Python itself, the answer has these instead. This
     * Python is gone, so start a new one.
     * - stopped: "stuck" or "crashed".
     * - reason: the browser's message about a crash.
     */
    async draw(request) {
      const answer = ask("draw", request).catch((error) => ({
        stopped: "crashed",
        reason: error.message,
      }));
      let timer;
      const stuck = new Promise((resolve) => {
        timer = setTimeout(() => resolve({ stopped: "stuck" }), STUCK_MS);
      });
      const first = await Promise.race([answer, stuck]);
      clearTimeout(timer);
      if (first.stopped) worker.terminate();
      return first;
    },
    /** Show the fallback for a pattern that stopped Python, until the mode or the source changes. */
    giveUp: (mode, source) => ask("give_up", { mode, source }),
  };
}
