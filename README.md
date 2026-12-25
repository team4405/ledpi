# LED Pi

The LEDs on Team 4405's robot. The robot code picks a mode, and students write a pattern that decides how that mode looks.

You can change a pattern in a web page and see it on a drawing of the strip. The page runs the same Python files that the tests check.

## Open the simulator

You need Python 3.11 or newer, and a copy of this repo.

1. Open a terminal in the repo's folder.
2. Start a small web server on your computer. On Windows, type `py` instead of `python3`.

   ```sh
   python3 -m http.server 8000 --bind 127.0.0.1
   ```

3. Open <http://127.0.0.1:8000/simulator/> in your browser.
4. Change the numbers in `COLOR` and watch the strip.

Opening `index.html` by double-clicking it doesn't work. The page needs the web server.

To stop the server, press Ctrl+C in the terminal.

## Run the tests

Set up once. This makes a private folder for the test tools, so nothing else on your computer changes except a browser that the tests use.

On Mac or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
```

On Windows, in Command Prompt:

```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
```

Then run every test with one command:

```sh
python -m unittest
```

In a new terminal, run the `activate` line again first. The same tests run on every pull request.

## Find your way around

| Folder | What is in it |
| --- | --- |
| `season/` | The mode list, the layout and the patterns. This is the part students edit |
| `engine/` | The shared code that turns a mode into LED colors |
| `simulator/` | The web page |
| `tests/` | The tests |
| `docs/` | Why we made our main choices |

[CONTEXT.md](CONTEXT.md) explains the words we use.

## License

[MIT](LICENSE). The Python runtime in `simulator/vendor/pyodide/` has [its own licenses](simulator/vendor/pyodide/README.md#licenses).
