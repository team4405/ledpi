// Lets the page from a public host open without internet. The browser runs this file
// between the page and the network. A laptop's simulate.py command doesn't need it.
//
// The kept copy has its own address: simulator/kept/ stands for the repo's folder. A
// page that opens there finds all its files there too, because it asks for them by
// their place next to it. So one page never mixes kept files with new ones.

const PAGE = new URL("./", self.location).href;
const REPO = new URL("../", PAGE).href;
const KEPT_REPO = new URL("kept/", PAGE).href;
const KEPT_PAGE = KEPT_REPO + PAGE.slice(REPO.length);

const CACHE = "simulator";

// After this long without an answer, open the kept copy. A laptop that is connected
// to a robot can wait a long time for an internet that isn't there.
const SLOW_MS = 4000;

const findKept = (address) => caches.match(address, { ignoreVary: true });

/** Open the page from the network, or go to the kept copy if the network doesn't work. */
async function openPage(request) {
  if (!(await findKept(PAGE))) return fetch(request);
  const slow = new Promise((resolve) => setTimeout(resolve, SLOW_MS));
  // Ask the host each time. Otherwise the browser can open its own old copy of only the page.
  const asked = fetch(request, { cache: "no-cache" });
  const answer = await Promise.race([asked, slow]).catch(() => null);
  return answer && answer.status < 500 ? answer : Response.redirect(KEPT_PAGE);
}

async function readKept(address) {
  const kept = await findKept(address);
  if (!kept) return Response.error();
  // A new answer, because the kept one would tell the browser its old address.
  return new Response(kept.body, {
    headers: { "Content-Type": kept.headers.get("Content-Type") },
  });
}

/**
 * Keep the page and these files in place of the copy from before. If one of them can't
 * be loaded, nothing changes. Return true if it worked.
 *
 * "force-cache" gets each file as the open page loaded it, from the browser's own
 * cache. So the copy is one version, even if the host has a new one by now. Two rare
 * mixes are left, if a new version arrives in the few seconds that a page takes to
 * open: between two of the page's files, as on any website, and here, for a file that
 * the browser didn't put in its cache.
 */
async function keep(files) {
  const cache = await caches.open(CACHE);
  const requests = [PAGE, ...files].map((file) => new Request(file, { cache: "force-cache" }));
  return cache.addAll(requests).then(
    () => true,
    () => false,
  );
}

self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (event) => {
  const { url, mode } = event.request;
  const address = url.split(/[?#]/)[0];
  if (address.startsWith(KEPT_REPO)) {
    event.respondWith(readKept(REPO + address.slice(KEPT_REPO.length)));
  } else if (mode === "navigate" && [PAGE, `${PAGE}index.html`].includes(address)) {
    event.respondWith(openPage(event.request));
  }
});

self.addEventListener("message", (event) => {
  event.waitUntil(keep(event.data).then((worked) => event.source.postMessage(worked)));
});
