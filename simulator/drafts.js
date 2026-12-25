// Keeps each pattern's draft in this browser, so it is still there after the page closes.
//
// A draft is { base, source }: the repo's version it was started from, and the
// student's own version.

import { REPO_NAME } from "./repo.js";

// Every simulator that runs on this computer shares one storage. The repo's name
// keeps the drafts of two seasons apart.
const PREFIX = `${REPO_NAME}/`;
const keyFor = (path) => PREFIX + path;

/** Get a pattern's draft, or null if there isn't one. */
export function readDraft(path) {
  try {
    const draft = JSON.parse(localStorage.getItem(keyFor(path)));
    return typeof draft?.source === "string" ? draft : null;
  } catch {
    return null; // The browser blocks storage, or the stored text is damaged.
  }
}

/** Keep a draft, or delete it by giving null. Return false if the browser can't. */
export function writeDraft(path, draft) {
  try {
    if (draft) localStorage.setItem(keyFor(path), JSON.stringify(draft));
    else localStorage.removeItem(keyFor(path));
    return true;
  } catch {
    return false; // The browser blocks storage, or it is full.
  }
}

/** Give each draft that changes in another open simulator: its path, and the draft or null. */
export function followOtherPages(report) {
  window.addEventListener("storage", ({ key }) => {
    if (!key?.startsWith(PREFIX)) return;
    const path = key.slice(PREFIX.length);
    report(path, readDraft(path));
  });
}
