# Start a season repo

After kickoff, make that year's repo from the starter. Then give it the modes, the layout and the patterns for the new game.

This guide makes `ledpi-2027` for `team4405`. Use your own year and your own organization in every step.

**Nobody has set up a real season repo with this guide yet.** GitHub and Netlify also change their pages sometimes. If a button has another name, look for one that means the same, and then fix this guide.

You need:

- a mentor who may make repos in the team's organization on GitHub. That person does the steps on GitHub and Netlify;
- the software mentor, who approves the mode list;
- a laptop with [Python](https://www.python.org/downloads/) 3.10 or newer, [Git](https://git-scm.com/downloads) and an editor, such as VS Code;
- a [Netlify](https://www.netlify.com/) account for the team, for the simulator site.

## Make the repo

1. Open the [starter](https://github.com/team4405/ledpi) on GitHub. You see its files.
2. Click **Use this template**. You see a small menu.

   If this button isn't there, the starter isn't marked as a template. A mentor with admin access can change that: in the starter's **Settings**, turn on **Template repository**.
3. Click **Create a new repository**. You see a form.
4. Under **Owner**, pick your team's organization. You see its name in front of the new repo's name.
5. Type the name, such as `ledpi-2027`. GitHub says if the name is free.
6. Pick **Public**. You see that this choice is marked. The simulator site and the rules below are made for a public repo.
7. Check **Include all branches**. You see that it is off. Leave it like that.
8. Click the button at the end of the form, which creates the repo. You see the new repo, with the same files and only one commit.

GitHub copies only the files. It doesn't copy who has access, the rules, any other setting, or the simulator site. So you set these up again in the next parts, for every season repo.

## Give people access

Only people who can write to the repo can approve a change.

1. In the new repo, click **Settings**. You see a list of settings on the left.
2. Click **Collaborators & teams**. You see who has access.
3. Click **Add people**. You see a search box.
4. Type the GitHub username of a student lead or a mentor. You see the people who fit.
5. Click the right person. GitHub asks for a role.
6. Pick **Write**. You see that this role is marked.
7. Click the button that adds the person. You see the name in the list.
8. Do steps 3 to 7 again for every other student lead and mentor. You see all of them in the list.

Other students can have **Write** too. Without it, they can still hand in patterns, from a fork.

## Make the simulator site

The site lets everyone use the simulator without installing anything. It also gives each pull request a preview link. The file `netlify.toml` in the repo already has the settings that Netlify needs.

1. Sign in to [Netlify](https://app.netlify.com/). You see your team's projects.
2. Click **Add new project**. You see ways to start.
3. Click **Import a Git repository**. You see a list of Git providers.
4. Pick **GitHub**. GitHub asks what Netlify may see.
5. Pick only the new season repo. You see its name, and no other repo.
6. Allow it. You see the repo in Netlify's list.
7. Pick the repo. You see the build settings.
8. Look at the branch. You see `main`. If not, change it to that.
9. Look at the build command. You see nothing there, because the simulator needs no build. Don't add any environment variables either. It needs no password and no key.
10. Click **Publish**. You see a log, and then an address that ends in `.netlify.app`.
11. Open **Project configuration**, then **General**, **Visitor access** and **Project visibility**. You see one choice for the site and one for previews.

    Some Netlify plans don't have this page. Then go on with step 15.
12. Make the site **public**. You see that this choice is marked. New projects can start private, and then only people with a Netlify login could see the simulator.
13. Make the previews **public** too. You see that both are public now.
14. Save. If you reload the page, you still see both as public.
15. Open **Project configuration**, then **Developer settings**, **Continuous deployment** and **Untrusted deploys policy**. You see **Require approval**. If not, change it to that. Then a person in your Netlify team has to allow each preview for somebody from outside, on the **Deploys** page.
16. Open the site's address in a private window. You see the simulator, and a moment later the strip lights up.
17. On the repo's page on GitHub, click the gear next to **About**. You see a box named **Website**.
18. Type the site's address in that box. You see it there.
19. Save. You see the address on the repo's page, so everyone can find the simulator.

Each merge into `main` makes the site again, and each pull request gets a preview. On Netlify's free plan, a merge uses some of the plan's [credits](https://docs.netlify.com/manage/billing/billing-for-credit-based-plans/how-credits-work/), and a preview uses none for its deploy. If the credits run out, the site stops until the next month. The simulator [on a laptop](../README.md#open-the-simulator) still works then.

## Put in the new name

From here on, you work on a laptop.

1. Follow [Get the newest code](add-a-mode.md#get-the-newest-code) for the **new** repo, but name the branch `start-season`. You see `Switched to a new branch 'start-season'`.
2. Change these places, one after another. You see the old text in the file, and the new text after you save.

   | File | Old text | New text |
   | --- | --- | --- |
   | `simulator/repo.js` | `team4405/ledpi` | `team4405/ledpi-2027` |
   | `docs/set-up-led-pi.md` | `team4405/ledpi/archive` | `team4405/ledpi-2027/archive` |
   | `docs/set-up-led-pi.md` | `bash ledpi-main/` | `bash ledpi-2027-main/` |
   | `docs/set-up-led-pi.md` | `rm -r ledpi-main` | `rm -r ledpi-2027-main` |
   | `README.md` | `# LED Pi` | `# LED Pi 2027` |
   | `CONTEXT.md` | `This repo is the starter that each season's repo is made from.` | `This repo is the season repo for 2027.` |

The first one makes the simulator's link open the right page on GitHub. The next three are for the commands that set up an LED Pi.

Are you from another team? Then also put in [your own logo, names and colors](../README.md#license).

Leave `LICENSE` as it is, with its year. The license says that this notice has to stay with the code. The guides still name the starter, and that is right.

## Say who approves what

A file in the repo says who has to approve a change to each file. GitHub calls these people **code owners**.

1. Make the file `.github/CODEOWNERS`, with this in it. The name has no ending. If the file is there already, change it. You see a comment and three lines.

   ```text
   # Who approves a change. The last line that fits a file counts.
   *                   @SOFTWARE-MENTOR
   /season/patterns/   @STUDENT-LEAD @MENTOR
   /season/layout.py   @STUDENT-LEAD @MENTOR
   ```

2. Put real GitHub usernames in place of the names in capital letters, and save. Keep the `@` in front of each one. You can put more than one person in a line, and then any one of them can approve. You see one line for each group of files.

| Change | Who approves |
| --- | --- |
| Patterns, their colors, and the layout | A student lead or a mentor |
| The engine, the limits, the mode list, the settings, the deploy command and everything else | The software mentor |

Nobody can approve their own pull request. So if the software mentor also changes code, add a second mentor to the first line.

Use usernames, not real names. The repo is public.

## Change the modes

For each mode, ask the software mentor and the people who write the robot code.

1. Read `season/modes.py`. You see the starter's modes.
2. For each new mode, follow [Write the pattern](add-a-mode.md#write-the-pattern). You see its file in `season/patterns/`.
3. For each new mode, follow [Add it to the mode list](add-a-mode.md#add-it-to-the-mode-list). You see it in the list.
4. For each mode that you don't need, do steps 2 to 5 of [Rename or remove a mode](add-a-mode.md#rename-or-remove-a-mode). Keep `DISABLED`, because every robot is disabled at some time, and a test uses this mode. You see one file in `season/patterns/` for each mode.

## Change the layout

The **layout** is the list of sections on this year's robot.

1. Write down the sections in wiring order: first the one where the colors come in, then the next one. You have a list of names.
2. Count the LEDs in each section. You have a number for each name.
3. Open `season/layout.py`, and put your own sections in place of the list. It looks like this:

   ```python
   LAYOUT = [
       {"name": "ring", "leds": 12, "center": (50, 70), "radius": 10},
       {"name": "left", "leds": 30, "start": (0, 0), "end": (0, 100)},
       {"name": "right", "leds": 30, "start": (100, 0), "end": (100, 100)},
       {"name": "sponsor", "leds": 24, "start": (20, 0), "end": (80, 0)},
       {"name": "climber", "leds": 20, "start": (30, 40), "end": (70, 40)},
   ]
   ```

   The start of that file explains what the numbers mean. You see your list after you save.
4. Start the simulator with `py simulate.py` on Windows, or with `python3 simulate.py` on a Mac. It opens in your browser. If it was open already, reload the page.
5. Under **Show**, pick **Section test**. You see each section in its own color, with its name. Check that each one is in the right place.
6. Under **Show**, pick **The mode's pattern**. You see the first mode.
7. Pick each mode, one after another. If a pattern uses a section that is gone, you see a message with the names that you can use.
8. Fix that pattern's file in `season/patterns/`, and save it. The message goes away.

The simulator can't see the real strip. When the robot is built, someone has to compare the layout with it, with the [section test](set-up-led-pi.md#if-something-goes-wrong) on the LED Pi.

## Change the settings

`season/settings.py` has the robot's address and what the LED Pi has to know about the strip.

1. Open the file with a mentor. You see a comment above each setting.
2. Compare each setting with this year's robot. Now you know which ones are different.
3. Change those, and save the file. You see the new values.

## Check the season and hand it in

1. Follow [Make the Java file](add-a-mode.md#make-the-java-file), which also checks your season. You see `The season is safe to use.`
2. Mark all your changes. This says nothing if it works.

   ```sh
   git add --all
   ```

3. Look at what you marked. You see only files that you wanted to change.

   ```sh
   git status
   ```

4. Commit them. You see your message.

   ```sh
   git commit -m "Start the 2027 season"
   ```

5. Send the branch to GitHub. You see a link that ends in `/pull/new/start-season`.

   ```sh
   git push -u origin start-season
   ```

6. With that link, follow steps 5 to 7 of [Hand it in](add-a-mode.md#hand-it-in). You see the page of your pull request.
7. Wait a few minutes. You see two green checks, `Check the season` and `Run all tests`, and a preview link from Netlify.
8. Open the preview link. You see the simulator with your modes and your layout.
9. Let the software mentor read everything. You see an approval or a comment on the page of your pull request.
10. After the approval, let the software mentor merge it. You see the changes in `main`.

If `Run all tests` fails at `test_the_sample_disabled_pattern_is_never_dimmed`, your strip is longer than the starter's. Then the rainbow of `DISABLED` needs too much current. Make it darker in `season/patterns/disabled.py`.

## Turn on the rules

Now protect `main`, so that every change needs a pull request, the checks and an approval. Do this within a week after your first pull request, because GitHub lets you pick only checks that passed in the last seven days.

1. In the repo's **Settings**, open **Rulesets** on the left. It can be under **Rules**. You see the list of rulesets. In a new repo, it is empty.
2. Click **New ruleset**, then **New branch ruleset**. You see a form.
3. Type a name, such as `Protect main`, in the box at the top. You see it there.
4. Set **Enforcement status** to **Active**. You see that word there now. Without it, the rules do nothing.
5. Look at the **Bypass list**. You see nobody in it. Leave it like that, so the rules are for everybody, mentors too.
6. Under **Target branches**, click **Add target**, then **Include default branch**. You see that the rules are for `main`.
7. Look at **Restrict deletions** and **Block force pushes**. You see that both are on. Leave them like that, so nobody can delete `main` or its history.
8. Turn on **Require a pull request before merging**. You see more choices under it. This one stops everybody from pushing straight to `main`.
9. Set **Required approvals** to 1. You see that number there now.
10. Turn on **Dismiss stale pull request approvals when new commits are pushed**. You see that it is on. Then a change after the approval needs a new one.
11. Turn on **Require review from Code Owners**. You see that it is on. This makes GitHub use the file `CODEOWNERS`.
12. Turn on **Require status checks to pass**. You see a list of checks, which is empty.
13. Add the check `Check the season`. You see it in the list.
14. Add the check `Run all tests`. You see both in the list.
15. Click **Create**. You see your ruleset, and it is active.

## Keep passwords out

The checks run code that nobody has read yet, so they must not have a password or a key.

1. In **Settings**, open **Secrets and variables**, then **Actions**. You see no secrets in any of the lists. If there is one, ask who needs it, and remove it from this repo.
2. In **Settings**, open **Actions**, then **General**. You see a part named **Workflow permissions**.
3. Pick the choice that only reads the repo's contents. You see that this choice is marked.
4. Save. If you reload the page, you still see the same choice.
5. In **Settings**, open **Advanced Security**. You see **Secret Protection**. This looks for passwords that somebody put in the repo by mistake.
6. If you see **Enable** next to **Secret Protection**, click it. GitHub explains what changes. If you don't see that button, it is on already. Then go on with step 8.
7. Click **Enable Secret Protection**. You see that it is on.
8. Turn on **Push protection** in the same place. You see that it is on. GitHub then stops a push that has a password in it.

## Try the rules

1. Let a student hand in a small change to a pattern, with [Your first pattern](first-pattern.md#hand-it-in). You see a new pull request.
2. Wait for the checks. You see two green checks and a preview link, but GitHub says that an approval is missing.
3. Open the preview link. You see the student's pattern on the strip.
4. Let a student lead open **Files changed** in the pull request. You see the change, in red and green.
5. Let the student lead click **Review changes**. You see a small form.
6. Pick **Approve**. You see that this choice is marked.
7. Click **Submit review**. You see that the pull request can be merged.
8. Make another pull request that changes one word in `README.md`. You see its page.
9. Let the student lead approve this one too. GitHub still says that an approval is missing, because this file needs the software mentor.

If one of these is different, look at `CODEOWNERS` on GitHub first. GitHub marks a line there if the person has no **Write** access or the name is wrong.

## Get it on the robot

1. If the LED Pi is new, follow the [setup guide](set-up-led-pi.md) first. You see `The LED Pi is set up.`
2. Follow [Change the robot code](add-a-mode.md#change-the-robot-code) with the people who write the robot code. One of its steps puts your code on the LED Pi. There you see the version of the new repo first, and `The new version runs.` at the end.

If you fix something that isn't only for this season, copy it back to the starter. [End of the season](end-of-season.md) says how.
