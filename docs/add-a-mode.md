# Add a mode

A **mode** is one thing that the robot is doing or needs to tell people. Each mode needs four things: a pattern, a place in the mode list, a new Java file, and a line in the robot code that picks it.

This guide adds a mode named `CLIMBING`. Use your own name in every step.

You need:

- a laptop with [Python](https://www.python.org/downloads/) 3.10 or newer, [Git](https://git-scm.com/downloads) and an editor, such as VS Code;
- the right to change the repo on GitHub. A mentor gives it to you.

Ask the software mentor before you start, because every change to the mode list needs their approval. Agree on two things:

- **The name.** Use capital letters, and `_` between two words, such as `LOW_BATTERY`. The repo is public, so the name must not give away your strategy.
- **When the robot shows it.** Somebody has to write that part in the robot code.

## Get the newest code

If you don't have a copy of the repo yet, start with step 1. If you have one, open a terminal in its folder and start with step 9. But if you haven't done steps 5 to 8 in this copy yet, do them first. Otherwise your real address can end up in your commits, where everyone can read it.

1. On the repo's page on GitHub, click **Code**. You see an address that ends in `.git`.
2. Open a terminal. You see a line where you can type.
3. Type `git clone`, a space and that address, and press Enter. You see `Cloning into`, and a new folder.
4. Type `cd`, a space and the name of the new folder, and press Enter. The terminal is now in the repo's folder.
5. Tell Git who you are, with your GitHub username in place of `NAME`. This says nothing if it works.

   ```sh
   git config user.name NAME
   ```

6. On GitHub, open your [email settings](https://github.com/settings/emails). You also get there with **Settings**, then **Emails**. If **Keep my email addresses private** is off, turn it on. Then you see an address there that ends in `@users.noreply.github.com`. GitHub made it for you, so you can hide your real one.
7. Give that address to Git, in place of `ADDRESS`. This says nothing if it works.

   ```sh
   git config user.email ADDRESS
   ```

8. Check it. You see the same address.

   ```sh
   git config user.email
   ```

   Git writes this name and this address in each of your commits, and everyone can read them on GitHub. So don't use your real name or your real address. These steps count only for this copy of the repo, so your other projects stay as they are. Do them once in every new copy.
9. Go to `main`, the version that everyone shares. You see `main` in the answer.

    ```sh
    git switch main
    ```

10. Get the newest changes. You see `Already up to date.` or a list of files.

    ```sh
    git pull
    ```

11. Start a branch, which is a separate line of changes. You see `Switched to a new branch`.

    ```sh
    git switch -c add-climbing
    ```

## Write the pattern

1. Make the file `season/patterns/climbing.py`. Its name is the mode's name in small letters. You see it next to the other patterns.
2. Copy this into it, and save it:

   ```python
   """CLIMBING: the alliance color, with yellow moving along both sides."""

   YELLOW = (255, 180, 0)


   def draw(strip, alliance, time):
       strip.fill(alliance.color)
       strip["left"].chase(YELLOW, time, speed=20, length=6, gap=6)
       strip["right"].chase(YELLOW, time, speed=20, length=6, gap=6)
   ```

   You make it your own in a moment. If your robot has no sections named `left` and `right`, use names from `season/layout.py`.

## Add it to the mode list

1. Open `season/modes.py`. You see the list `MODES`.
2. Add this line above the `]`, and save the file. You see your mode at the end of the list.

   ```python
       "CLIMBING",
   ```

## See it in the simulator

1. In the terminal, start the simulator. It opens in your browser. If it was open already, reload the page.

   | Your computer | Command |
   | --- | --- |
   | Windows | `py simulate.py` |
   | Mac | `python3 simulate.py` |

2. Under **Mode**, pick **CLIMBING**. You see the alliance color, and yellow moving along both sides.
3. In your editor, change the colors in `season/patterns/climbing.py`, and save it. The strip changes in about a second.
4. Under **Alliance**, pick **Blue**. You see your pattern with blue in place of red.
5. Pick **Unknown**. You see your pattern with a dim white. It should be easy to tell from the other modes each time.
6. In the terminal, press Ctrl+C. You see `The simulator has stopped.`

## Make the Java file

The robot code has a copy of the mode list, in a Java file. A command makes that file, so nobody has to type the names twice.

1. Make it again:

   | Your computer | Command |
   | --- | --- |
   | Windows | `py make_java.py` |
   | Mac | `python3 make_java.py` |

   You see `java/leds/LedMode.java now matches season/modes.py.` and a version. Never change this file by hand.
2. Check your season:

   | Your computer | Command |
   | --- | --- |
   | Windows | `py check.py` |
   | Mac | `python3 check.py` |

   You see `The season is safe to use.` If you see a problem, fix it and run the same command again.

## Hand it in

1. Mark your changes. This says nothing if it works.

   ```sh
   git add season java
   ```

2. Look at what you marked. Under `Changes to be committed`, you see your pattern, `modes.py` and `LedMode.java`.

   ```sh
   git status
   ```

3. Commit them. A **commit** is one saved step, with a message that everyone can read. You see your message and `3 files changed`.

   ```sh
   git commit -m "Add the CLIMBING mode"
   ```

   If you see `Author identity unknown`, do steps 5 to 8 of [Get the newest code](#get-the-newest-code), and then this step again.

4. Send your branch to GitHub. If Git asks you to sign in, do that. You see a link that ends in `/pull/new/add-climbing`.

   ```sh
   git push -u origin add-climbing
   ```

   If Git can't sign you in, open the repo's folder in [GitHub Desktop](https://desktop.github.com/) and send your branch from there.
5. Open the link in your browser. You see boxes for a title and a description. If you don't see the link, click **Compare & pull request** on the repo's page.
6. In the description, write what the mode is for, and when the robot shows it. You see your text in the box.
7. Click **Create pull request**. You see the page of your pull request.

The software mentor approves the mode list, and a student lead or a mentor approves the pattern. If [the rules](start-a-season-repo.md#turn-on-the-rules) are on in your repo, GitHub waits for both. If they aren't, ask both people to look at it before anyone merges it. [What happens next](first-pattern.md#what-happens-next) says what else you see on that page.

## Change the robot code

Do this after your pull request is merged. The robot code is in another repo. If it doesn't have the folder `leds` yet, [add it](../README.md#add-them-to-the-robot-code) first.

1. In the LED repo's folder, go back to `main` with `git switch main`. You see `Switched to branch 'main'`.
2. Get the merged code with `git pull`. You see `modes.py` in the list of files.
3. Copy `java/leds/LedMode.java` into the robot code's folder `src/main/java/leds`, in place of the old one. The file there now has `CLIMBING`.
4. In the robot code, open its own copy of `Leds.java`. You see the methods `update` and `pickMode`. Don't change the copy in this repo. It is only an example.
5. Change the method `update`, so it also takes `isClimbing`. You see that name twice in the method then:

   ```java
   public void update(boolean isAiming, boolean isReady, boolean isClimbing) {
     modePublisher.set(pickMode(isAiming, isReady, isClimbing).name());
     alliancePublisher.set(findAlliance());
   }
   ```

6. Change the first line of `pickMode` in the same way. You see three values in its brackets then:

   ```java
   private LedMode pickMode(boolean isAiming, boolean isReady, boolean isClimbing) {
   ```

7. Add these lines to `pickMode`, at the place that fits. The first `if` that is true wins. Above `if (isReady)`, `CLIMBING` wins over `READY`. You see the order from top to bottom. [Choose which mode wins](../README.md#choose-which-mode-wins) explains it.

   ```java
   if (isClimbing) {
     return LedMode.CLIMBING;
   }
   ```

8. In `Robot.java`, give `update` the new value. You see three values in its brackets then. `isClimbing` is `true` or `false`, and your code knows when the robot climbs.

   ```java
   leds.update(isAiming, isReady, isClimbing);
   ```

9. Build the robot code. It builds without a mistake. If a mode's name is wrong, Java shows you the line.
10. [Deploy the LED code](deploy.md) to the LED Pi. You see `The new version runs.` Do this before the next step, because an LED Pi that doesn't know a mode shows purple and yellow blocks.
11. Put the new robot code on the robot. When the robot climbs, the strip shows your pattern.

You can try the new mode without a robot. [Try the LEDs on a laptop](../README.md#try-the-leds-on-a-laptop) has a pretend robot that can send it.

## Rename or remove a mode

A new name is the same as a new mode in place of the old one. So the robot code has to change too.

1. Follow [Get the newest code](#get-the-newest-code), but give the branch a name that fits, such as `remove-aiming`. You see `Switched to a new branch`.
2. In `season/modes.py`, change the name, or delete its line. You see the new list.
3. In `season/patterns/`, rename the pattern's file in the same way, or delete it. You see one file for each mode in the list.
4. Search for the old name in `java/leds/Leds.java`. You see each place that uses it, or nothing. If you see nothing, go on with step 6.
5. In each place, put in the new name, or a mode that is still in the list. You don't see the old name any more. A test compiles this example, so it can use only modes that are in the list. This is the one reason to change it.
6. Follow [Make the Java file](#make-the-java-file), which also checks your season. You see `The season is safe to use.`
7. [Hand it in](#hand-it-in). You see the page of your pull request.
8. After the merge, copy `LedMode.java` into the robot code, as [above](#change-the-robot-code). If the robot code still uses the old name, it doesn't compile, and Java shows you the line.
