// The estimated current, and a message when the current limit dims the strip.

// Change the numbers in the message at most this often, so it can be read.
const MESSAGE_MS = 1000;

/** Round up, so a frame that is just over the limit never seems to need only the limit. */
const roundUp = (amps) => (Math.ceil(amps * 100) / 100).toFixed(2);

/**
 * Return a function that shows the current for one frame.
 *
 * Give it the engine's frame, and some text that says what the page is showing.
 * The message stays while that text is the same, because a moving pattern can go
 * over the limit and back many times. It gives the most that was needed so far.
 *
 * Give it nothing to clear the current and the message.
 */
export function showCurrentIn(readout, message, limit) {
  let lastShowing;
  let mostNeeded = 0;
  let changedAt;

  return (frame, showing) => {
    readout.textContent = frame ? `Estimated current: ${frame.amps.toFixed(1)} A` : "";

    if (showing !== lastShowing) {
      lastShowing = showing;
      mostNeeded = 0;
      changedAt = -Infinity;
    }
    if (frame?.dimmed) mostNeeded = Math.max(mostNeeded, frame.needed_amps);
    if (mostNeeded === 0) {
      message.textContent = "";
      return;
    }
    const what = frame.fallback ? "The alliance color" : "This pattern";
    const text =
      `${what} needs ${roundUp(mostNeeded)} A. The limit is ${limit} A. ` +
      "The whole strip is dimmed whenever it needs more.";
    const now = performance.now();
    if (text !== message.textContent && now - changedAt >= MESSAGE_MS) {
      message.textContent = text;
      changedAt = now;
    }
  };
}
