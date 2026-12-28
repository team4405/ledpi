// The editor: the mode's pattern as the student has it now.
//
// A pattern's draft shows until the student goes back to the repo's version, even
// if that version changes. A pattern without a draft shows the repo's version.

import { CAN_COPY, startCopyButton } from "./copy.js";
import { followOtherPages, readDraft, writeDraft } from "./drafts.js";
import { IS_KEPT_COPY } from "./offline.js";
import { pageOnGitHub } from "./repo.js";

// Wait for a short stop in typing, so half-typed code doesn't show a mistake.
const TYPING_PAUSE_MS = 300;

const editor = document.querySelector("#editor");
const editorLabel = document.querySelector("#editor-label");
const editorNote = document.querySelector("#editor-note");
const draftWarning = document.querySelector("#draft-warning");
const download = document.querySelector("#download");
const copy = document.querySelector("#copy");
const copyStatus = document.querySelector("#copy-status");
const github = document.querySelector("#github");
const reset = document.querySelector("#reset");
const resetQuestion = document.querySelector("#reset-question");
const resetDetails = document.querySelector("#reset-details");

const DRAFTS_ARE_KEPT = "Your changes are kept in this browser, on this computer.";

const fileName = (path) => path.split("/").at(-1);

/** Save text as a file, in the place where the browser puts downloads. */
function saveFile(name, text) {
  const link = document.createElement("a");
  // A plain type, so no browser adds its own ending to the name.
  link.href = URL.createObjectURL(new Blob([text], { type: "application/octet-stream" }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000); // Long after it is saved.
}

/** Say what is unusual about a draft, or nothing. */
function findWarning({ path, repoVersion, draft, kept }) {
  if (draft && !kept) {
    return "This browser can't keep your draft. Download it before you close the page.";
  }
  if (draft && draft.base !== repoVersion) {
    return (
      `${fileName(path)} has changed since you started this draft. ` +
      "The strip still shows your draft. " +
      "To see the changed file, go back to the repo's version."
    );
  }
  return "";
}

/**
 * Turn the editor on.
 *
 * repoPatterns: each mode with its pattern's path in the repo, and the repo's version.
 * modes: the group of mode controls.
 *
 * Return two functions:
 * - read: gives the chosen mode, and the code to run for it.
 * - setRepoVersion: takes a pattern's path, and what the repo has now.
 */
export function startEditor(repoPatterns, modes) {
  // kept: false if the browser couldn't keep the draft.
  // apart: true if another page has its own draft, and this page couldn't keep its text.
  const patterns = new Map(
    repoPatterns.map(({ mode, path, source }) => {
      const draft = readDraft(path);
      return [mode, { path, repoVersion: source, draft, kept: true, apart: false }];
    }),
  );
  const findPattern = (path) => [...patterns.values()].find((pattern) => pattern.path === path);
  let mode;
  let shown; // The chosen mode's pattern.
  let running; // The code to run. It follows the editor after a pause in typing.
  let typing;
  const clearCopied = startCopyButton(copy, copyStatus, () => editor.value, "pattern");

  const setDraft = (pattern, draft) => {
    pattern.draft = draft;
    pattern.kept = !pattern.apart && writeDraft(pattern.path, draft);
  };

  /**
   * Text that is the same as the repo's version isn't a draft. The kept copy of the
   * page can't tell, because the repo can have a newer version.
   */
  const isRepoVersion = (pattern, source) => !IS_KEPT_COPY && source === pattern.repoVersion;

  const endFinishedDraft = (pattern) => {
    if (pattern.draft && isRepoVersion(pattern, pattern.draft.source)) setDraft(pattern, null);
  };

  const showDraftState = () => {
    reset.hidden = !shown.draft; // There is nothing to go back from.
    editorNote.textContent = shown.kept ? DRAFTS_ARE_KEPT : "";
    // Screen readers read the warning when it changes, so change it only when needed.
    const warning = findWarning(shown);
    if (draftWarning.textContent !== warning) draftWarning.textContent = warning;
  };

  const showPattern = () => {
    clearCopied();
    clearTimeout(typing);
    running = shown.draft?.source ?? shown.repoVersion;
    editor.value = running;
    showDraftState();
  };

  const openPattern = () => {
    mode = modes.querySelector("input:checked").value;
    shown = patterns.get(mode);
    editorLabel.textContent = `Pattern for ${mode}`;
    github.textContent = `Open ${fileName(shown.path)} on GitHub (new tab)`;
    github.href = pageOnGitHub(shown.path);
    showPattern();
  };

  const followTyping = () => {
    clearCopied();
    const source = editor.value;
    const base = shown.draft?.base ?? shown.repoVersion;
    setDraft(shown, isRepoVersion(shown, source) ? null : { base, source });
    showDraftState();
    clearTimeout(typing);
    typing = setTimeout(() => {
      running = source;
    }, TYPING_PAUSE_MS);
  };

  const askToReset = () => {
    const file = fileName(shown.path);
    resetDetails.textContent = `This deletes your draft of ${file}. You can't get it back.`;
    resetQuestion.returnValue = ""; // It still has the answer from last time.
    resetQuestion.showModal();
  };

  const readAnswer = () => {
    if (resetQuestion.returnValue !== "delete") return;
    setDraft(shown, null);
    showPattern();
    editor.focus();
  };

  const followOtherPage = (path, draft) => {
    const pattern = findPattern(path);
    if (!pattern) return; // A pattern that isn't in this season any more.
    // Text that is only on this page stays here, and never replaces the other page's.
    pattern.apart = Boolean(pattern.draft) && !pattern.kept;
    if (pattern.apart) return;
    Object.assign(pattern, { draft, kept: true });
    if (pattern !== shown) return;
    resetQuestion.close(); // It was about the text from before.
    showPattern();
  };

  const setRepoVersion = (path, source) => {
    const pattern = findPattern(path);
    if (pattern.repoVersion === source) return;
    pattern.repoVersion = source;
    endFinishedDraft(pattern);
    if (pattern !== shown) return;
    if (pattern.draft) showDraftState();
    else showPattern();
  };

  patterns.forEach(endFinishedDraft);
  openPattern();
  modes.addEventListener("change", openPattern);
  editor.addEventListener("input", followTyping);
  download.addEventListener("click", () => saveFile(fileName(shown.path), editor.value));
  reset.addEventListener("click", askToReset);
  resetQuestion.addEventListener("close", readAnswer);
  followOtherPages(followOtherPage);
  editor.disabled = false;
  download.disabled = false;
  copy.disabled = false;
  copy.hidden = !CAN_COPY;

  return { read: () => ({ mode, source: running }), setRepoVersion };
}
