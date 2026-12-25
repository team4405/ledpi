// Runs Python in the background, so a pattern that never ends can't freeze the page.
//
// It copies the real engine and season files into the browser's Python. It sends
// the page one message when it is ready, and one answer for each request after that.

import { loadPyodide } from "./vendor/pyodide/pyodide.mjs";

const REPO = new URL("../", import.meta.url);

// A web page can't list a folder, so a new engine file must be added here.
// Pattern files are found through the mode list.
const FILES = [
  "engine/__init__.py",
  "engine/alliance.py",
  "engine/engine.py",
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

async function start() {
  const python = await loadPyodide({
    indexURL: new URL("simulator/vendor/pyodide/", REPO).href,
  });
  await Promise.all(FILES.map((path) => copyFile(python, path)));
  python.runPython('import sys; sys.path.insert(0, "/ledpi")');

  const bridge = python.pyimport("simulator.bridge");
  const patterns = JSON.parse(bridge.pattern_files());
  await Promise.all(patterns.map((path) => copyFile(python, path)));
  return bridge;
}

try {
  const bridge = await start();
  self.onmessage = ({ data }) => {
    self.postMessage(JSON.parse(bridge.draw(JSON.stringify(data))));
  };
  self.postMessage(JSON.parse(bridge.describe()));
} catch (error) {
  self.postMessage({ failure: error.message });
}
