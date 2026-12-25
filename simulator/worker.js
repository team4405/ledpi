// Runs Python in the background, so a pattern that never ends can't freeze the page.
//
// It copies the real engine and season files into the browser's Python. It sends
// the page one message when it is ready, and one answer for each request after that.
// A request has the name of a function in the bridge, and what to give it.

import { loadPyodide } from "./vendor/pyodide/pyodide.mjs";

const REPO = new URL("../", import.meta.url);

// A web page can't list a folder, so a new engine file must be added here.
// Pattern files are found through the mode list.
const FILES = [
  "engine/__init__.py",
  "engine/alliance.py",
  "engine/built_in.py",
  "engine/dimming.py",
  "engine/engine.py",
  "engine/explain.py",
  "engine/limits.py",
  "engine/mistakes.py",
  "engine/season.py",
  "engine/strip.py",
  "season/layout.py",
  "season/modes.py",
  "simulator/bridge.py",
];

async function copyFile(python, path) {
  // "no-cache" makes the browser ask if the file has changed.
  const response = await fetch(new URL(path, REPO), { cache: "no-cache" });
  if (!response.ok) {
    throw new Error(`The file ${path} could not be loaded.`);
  }
  const target = `/ledpi/${path}`;
  python.FS.mkdirTree(target.slice(0, target.lastIndexOf("/")));
  python.FS.writeFile(target, await response.text());
}

/** Read an answer from the bridge. It has a failure if the mode list or the layout is wrong. */
function read(answer) {
  const result = JSON.parse(answer);
  if (result.failure) throw new Error(result.failure);
  return result;
}

async function start() {
  const python = await loadPyodide({
    indexURL: new URL("simulator/vendor/pyodide/", REPO).href,
  });
  await Promise.all(FILES.map((path) => copyFile(python, path)));
  python.runPython('import sys; sys.path.insert(0, "/ledpi")');

  const bridge = python.pyimport("simulator.bridge");
  const patterns = read(bridge.pattern_files());
  await Promise.all(patterns.map((path) => copyFile(python, path)));
  return bridge;
}

try {
  const bridge = await start();
  self.onmessage = ({ data }) => {
    self.postMessage(read(bridge[data.call](JSON.stringify(data.request))));
  };
  self.postMessage(read(bridge.start()));
} catch (error) {
  self.postMessage({ failure: error.message });
}
