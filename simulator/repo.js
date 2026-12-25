// Where this repo is on GitHub. A season repo made from the starter must change this line.
export const REPO_NAME = "team4405/ledpi";

/** The address of a file's page on GitHub. */
export const pageOnGitHub = (path) =>
  `https://github.com/${REPO_NAME}/blob/main/${path.split("/").map(encodeURIComponent).join("/")}`;
