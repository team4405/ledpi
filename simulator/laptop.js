// On a laptop, the simulator follows the pattern files in the student's copy of the repo.

/** True if this page comes from this computer, and not from a public host. */
export const ON_LAPTOP = ["127.0.0.1", "localhost"].includes(location.hostname);

const CHECK_MS = 500;

// Some editors take a file away for a moment to save it. After this many checks, it is gone.
const CHECKS_UNTIL_MISSING = 4;

const filesWarning = document.querySelector("#files-warning");

const wait = (time) => new Promise((resolve) => setTimeout(resolve, time));

/** Read a file as it is right now. Give null if it isn't there. */
async function readFile(path) {
  // Never use a kept copy. Two saves in one second can look the same to the browser.
  const response = await fetch(new URL(`../${path}`, import.meta.url), { cache: "no-store" });
  if (!response.ok) return null;
  // The editor on the page ends every line in one way, so do the same here.
  return (await response.text()).replace(/\r\n?/g, "\n");
}

/** Say which file is missing, or nothing. */
function findWarning(paths, checksWithout) {
  const missing = paths.find((path) => checksWithout.get(path) >= CHECKS_UNTIL_MISSING);
  if (!missing) return "";
  const slash = missing.lastIndexOf("/");
  return (
    `${missing.slice(slash + 1)} is missing from ${missing.slice(0, slash)}. ` +
    "The simulator still uses the last text it had."
  );
}

/** Keep checking these files. Report each one's path and text, every time. */
export async function followFiles(paths, report) {
  const checksWithout = new Map(paths.map((path) => [path, 0]));
  for (;;) {
    await wait(CHECK_MS);
    let texts = [];
    let warning;
    try {
      texts = await Promise.all(paths.map(readFile));
    } catch {
      warning =
        "The page can't see the files you save. " +
        "Check that the simulate.py command is still running.";
    }
    texts.forEach((text, index) => {
      const path = paths[index];
      checksWithout.set(path, text === null ? checksWithout.get(path) + 1 : 0);
      if (text !== null) report(path, text);
    });
    warning ??= findWarning(paths, checksWithout);
    if (filesWarning.textContent !== warning) filesWarning.textContent = warning;
  }
}
