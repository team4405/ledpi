// Starts Python in the background and asks it for frames.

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
  const worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
  const setup = await nextMessage(worker);
  if (setup.failure) throw new Error(setup.failure);

  return {
    /** What the page needs to begin: each mode with its pattern's source, and the layout. */
    setup,
    /**
     * Ask for one frame. Wait for the answer before asking again.
     *
     * The answer has one of these:
     * - colors: the color of every LED.
     * - mistake: Python's message about the pattern.
     * - stopped: "stuck" or "crashed". This Python is gone, so start a new one.
     */
    async draw(request) {
      const answer = nextMessage(worker).catch(() => ({ stopped: "crashed" }));
      worker.postMessage(request);
      let timer;
      const stuck = new Promise((resolve) => {
        timer = setTimeout(() => resolve({ stopped: "stuck" }), STUCK_MS);
      });
      const first = await Promise.race([answer, stuck]);
      clearTimeout(timer);
      if (first.stopped) worker.terminate();
      return first;
    },
  };
}
