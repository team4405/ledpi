// Lets the page from a public host open without internet. It asks the service worker
// to keep a copy of every file.

const note = document.querySelector("#offline-note");

/** True if this page is the kept copy. The service worker gives it this address. */
export const IS_KEPT_COPY = location.pathname.includes("/simulator/kept/");

// The page has two addresses, and the browser can have another version for each one.
// Always use the short one, so the kept copy has the page that was opened.
if (location.pathname.endsWith("/index.html")) location.replace("./");

document.querySelector("#kept-copy-warning").hidden = !IS_KEPT_COPY;

let pythonWorker = new URL("worker.js", import.meta.url);

/**
 * The address to start Python from.
 *
 * Python starts again after a pattern stops it. The kept copy then has the same
 * version as this page, even if the network is off or the host has a new version. (A
 * page that opened later can have replaced the copy. Reloading this page fixes that.)
 */
export const findPythonWorker = () => pythonWorker;

/** Keep the page's own files, and these other ones. Say if it worked. */
export async function keepForOffline(files) {
  if (!navigator.serviceWorker) throw new Error("This browser has no service workers.");
  navigator.serviceWorker.addEventListener("message", ({ data: worked }) => {
    if (worked) pythonWorker = new URL("kept/simulator/worker.js", import.meta.url);
    note.textContent = worked
      ? "This page now also works without internet on this computer."
      : "Your browser couldn't keep this version for use without internet. " +
        "Reload the page to try again.";
  });
  await navigator.serviceWorker.register(new URL("service-worker.js", import.meta.url));
  const { active } = await navigator.serviceWorker.ready;

  const loaded = performance.getEntriesByType("resource").map(({ name }) => name);
  const own = loaded.filter((address) => address.startsWith(location.origin));
  // The page doesn't wait for the logo and the tab's icon, so they can still be on their way.
  const pictures = [...document.querySelectorAll("header use, link[rel=icon]")].map(
    (element) => new URL(element.getAttribute("href"), location.href).href,
  );
  // Without the part after "#", so that no file is in the list twice.
  const addresses = [...own, ...pictures, ...files].map((address) => address.split("#")[0]);
  active.postMessage([...new Set(addresses)]);
}
