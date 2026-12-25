# Python for the browser

These files are Pyodide 0.29.5, which runs Python 3.13.2 in a web page. They are stored here so the simulator doesn't need another site. Don't edit them.

- **Project:** https://github.com/pyodide/pyodide
- **Release file:** https://github.com/pyodide/pyodide/releases/download/0.29.5/pyodide-core-0.29.5.tar.bz2
- **SHA-256 of the release file:** `ab08aafc11a3c9a0fe73825eb2cec78bda9464348dd17414e7ec0132ef3451e8`
- **Source code:** https://github.com/pyodide/pyodide/tree/0.29.5

We kept only the files the simulator loads, with no changes:

| File | SHA-256 |
| --- | --- |
| `pyodide.mjs` | `510ca14305230018f50c40fb81be673afd68080e70ce7733fcce6600dd6a1714` |
| `pyodide.asm.js` | `356c42f69e1695397e9d8670bd3c2e678248cde76e18bdae1731e848537b47d7` |
| `pyodide.asm.wasm` | `54309a5a2cfd757b1f0fdbc9093c92503f7b341500110329d932487183912718` |
| `python_stdlib.zip` | `831fd1e535084b972f87c6a35275de3d236efd5166f5e77ce89497710635e73c` |
| `pyodide-lock.json` | `14d2c2dba101277999e17135e653d8f15389ad1437f53eae213bf0c3cdff723d` |

## Licenses

Pyodide uses the Mozilla Public License 2.0, in [LICENSE](LICENSE). Python uses the license in [LICENSE-python](LICENSE-python). The MIT license for the rest of this repo doesn't cover this folder.

## Change the version

1. Download the `pyodide-core` file for the new version from the project's releases page.
2. Check its SHA-256 against the one on that page.
3. Replace the five files above, and both license files if they changed.
4. Update this page, then run the tests.

Choose a version with the same Python as the LED Pi, such as 3.13, so patterns work the same in both places.
