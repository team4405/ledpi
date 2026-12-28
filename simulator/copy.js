// The buttons that copy text. Each one has its own place for a short message.

let last; // The last click. Only this one says something, on the whole page.

/** False if this browser can't copy for a page. Then the buttons would do nothing. */
export const CAN_COPY = Boolean(navigator.clipboard);

/**
 * Make this button copy what readText returns.
 *
 * status: the element that says how it went. Screen readers need its role.
 * what: the name of the text, for the message when copying fails.
 *
 * Return a function that takes the message away, for when it isn't true any more.
 */
export function startCopyButton(button, status, readText, what) {
  button.addEventListener("click", async () => {
    if (last) last.status.textContent = "";
    const click = { status };
    last = click;
    let words = "Copied.";
    try {
      await navigator.clipboard.writeText(readText());
    } catch {
      words = `That didn't work. Select the whole ${what} and copy it by hand.`;
    }
    if (click === last) status.textContent = words;
  });

  return () => {
    if (last?.status !== status) return;
    status.textContent = "";
    last = undefined; // A slow copy of the old text then says nothing.
  };
}
