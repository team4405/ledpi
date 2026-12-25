# End of the season

During a season, you fix things that every season needs, such as a mistake in the engine or a step in a guide that wasn't clear. Next year's repo is made from the starter, not from this year's repo. So a fix that stays only in the season repo is lost.

This guide copies the useful fixes from `ledpi-2027` back to the starter, `ledpi`. Use your own year in every step. Do it before the next kickoff, before anyone makes the next season repo. You can also do it during the season, right after a fix.

You need:

- a copy of the season repo and a copy of the starter, on the same laptop. [Get the newest code](add-a-mode.md#get-the-newest-code) says how to get each one;
- [Python](https://www.python.org/downloads/) 3.10 or newer, and [Git](https://git-scm.com/downloads);
- the right to change the starter on GitHub. A mentor gives it to you.

## See what changed

1. Open a terminal in the folder of the season repo. You see its name in the terminal, such as `ledpi-2027`.
2. Go to `main`. You see `main` in the answer.

   ```sh
   git switch main
   ```

3. Get the newest changes. You see `Already up to date.` or a list of files.

   ```sh
   git pull
   ```

4. Find the first commit of the season. It has the files as they came from the starter. You see one long ID.

   ```sh
   git rev-list --max-parents=0 HEAD
   ```

5. List every file that changed since then, with that ID in place of `ID`.

   ```sh
   git diff --name-status --no-renames ID HEAD
   ```

   You see one file in each line. The letter in front says what happened: `M` is changed, `A` is new and `D` is deleted. If the list is longer than the window, press the space bar to go on, and `q` to close it.
6. Look for each file in the table below. If a file and its folder both have a line, the line of the file counts. Now you know which files go back.

## Which files go back

A simple way to remember it: what belongs to this game or this robot stays. What helps every season goes back.

| File or folder | Goes back? | Why |
| --- | --- | --- |
| `season/` | No | These are this season's modes, layout, colors, patterns and settings. The starter keeps its sample season |
| `java/leds/LedMode.java` | No | It is made from this season's mode list |
| `java/leds/Leds.java` | Only a fix | A fix to the example goes back. This season's modes stay |
| `engine/` | Yes | Every season uses the engine |
| `engine/limits.py` | Ask first | The software mentor decides if a new limit is right for every robot |
| `simulator/` | Yes | Every season uses the simulator |
| `simulator/repo.js` | No | It has the name of the season repo |
| `simulate.py`, `check.py`, `make_java.py`, `deploy.py`, `run_leds.py`, `pretend_robot.py`, `set_up_led_pi.sh` | Yes | Every season uses these commands |
| `season_check/`, `deploying/`, `led_pi/` | Yes | They are the inside of those commands |
| `requirements.txt`, `requirements-2027.txt`, `requirements-dev.txt`, `requirements-led-pi.txt` | Yes | Newer packages that worked all season are good for the next one |
| `tests/` | Yes | Copy the tests that belong to a fix. A test about this season's modes stays |
| `docs/` | By hand | Copy only the sentences that got better. The setup guide has the name of the season repo in it |
| `README.md`, `CONTEXT.md` | By hand | The same. They have the season's name too |
| `.github/` | Yes | The checks that run on every pull request |
| `.github/CODEOWNERS` | No | Each repo has its own list of people who approve |
| `netlify.toml`, `.gitignore`, `.gitattributes` | Yes | Every season uses these settings |
| `LICENSE` | No | It is the same in both |

Did you write a pattern that other teams could use too? It still stays in the season repo, and that repo is public. If a part of it would be a good helper, such as `chase`, talk to the software mentor about adding it to the engine.

## Copy the fixes

1. Open a terminal in the folder of the starter. You see its name in the terminal, such as `ledpi`.
2. Go to `main`. You see `main` in the answer.

   ```sh
   git switch main
   ```

3. Get the newest changes. You see `Already up to date.` or a list of files.

   ```sh
   git pull
   ```

4. Start a branch. You see `Switched to a new branch 'fixes-from-2027'`.

   ```sh
   git switch -c fixes-from-2027
   ```

5. Get the season repo's code, without changing any file yet. You see `FETCH_HEAD` in the answer. That is Git's name for what you just got.

   ```sh
   git fetch https://github.com/team4405/ledpi-2027.git main
   ```

6. Copy one file that goes back, with its own name in place of `engine/strip.py`. This says nothing if it works.

   ```sh
   git checkout FETCH_HEAD -- engine/strip.py
   ```

7. Do step 6 again for every other file that has a "Yes" and the letter `M` or `A`. This says nothing if it works.
8. For every file that has a "Yes" and the letter `D`, type `git rm` and the file's name. You see `rm` and that name.
9. For each file that says "Ask first", ask the software mentor. You get a yes or a no. After a yes, copy the file as in step 6. After a no, leave it out.
10. For each file that says "By hand" or "Only a fix", open it in both folders. You see the season's version and the starter's version.
11. Copy only the lines that got better, and save the starter's file. You see your changes in it.
12. Mark everything. This says nothing if it works.

    ```sh
    git add --all
    ```

13. Look at every line that will change. Green lines are new, and red lines go away. Press `q` to close it.

    ```sh
    git diff --staged
    ```

    If a red line has nothing to do with your fix, the starter has a newer version of that file. Then type `git restore --staged --worktree` and the file's name, copy your fix into that file by hand, and go on with step 12 again.
14. Check the starter's sample season, with `py check.py` on Windows or `python3 check.py` on a Mac. You see `The season is safe to use.`
15. Commit the fixes, with a message that says what is better now. You see your message.

    ```sh
    git commit -m "Bring back fixes from the 2027 season"
    ```

16. Send the branch to GitHub. You see a link that ends in `/pull/new/fixes-from-2027`.

    ```sh
    git push -u origin fixes-from-2027
    ```

17. With that link, follow steps 5 to 7 of [Hand it in](add-a-mode.md#hand-it-in). You see the page of your pull request.
18. Look at the top of that page. You see `ledpi`, and not `ledpi-2027`, because the fixes go to the starter.
19. Wait a few minutes. You see two green checks, `Check the season` and `Run all tests`. If one is red, its log says what to fix.
20. Let the software mentor read your fixes. You see an approval or a comment on the page of your pull request.
21. After the approval, let the software mentor merge it. You see your fixes in the starter.

If you have many fixes, make one pull request for each of them. They are easier to read that way.

## After that

- **Leave the season repo as it is.** It shows how that year's robot worked, and other teams can learn from it.
- **Leave the starter's sample season as it is.** It isn't tied to any game, so everyone can start from it.
- **Next year,** [start a season repo](start-a-season-repo.md) from the starter again. Your fixes are in it from the first day.
