# Your first pattern

Change how the LEDs look in one mode, and hand in your change. You do all of it in a browser, and you don't install anything.

You need:

- a computer with a keyboard;
- a [GitHub account](https://github.com/signup). It's free;
- the address of your team's simulator. Look on the repo's page on GitHub, under **About**, or ask a student lead or a mentor. If your team has no address yet, [open the simulator on your own computer](../README.md#open-the-simulator) first. The steps after that are the same.

## Open the simulator

1. Open the simulator's address in your browser. You see `Starting Python. This can take a few seconds.` When that line goes away, the strip lights up.
2. Under **Mode**, pick **TELEOP**. You see its pattern in a box named **Pattern for TELEOP**.
3. Under **Alliance**, pick **Blue**. The strip turns blue, unless somebody has already changed this pattern.

## Change the pattern

The strip follows what you type. You can't break anything, because the repo gets your change only after you hand it in.

1. Delete everything in the box **Pattern for TELEOP**. You see a message about a mistake, because the pattern is empty.
2. Copy this into the empty box:

   ```python
   """TELEOP: the alliance color, with a ring that fades."""

   RING_COLOR = (255, 255, 255)


   def draw(strip, alliance, time):
       strip.fill(alliance.color)
       strip["ring"].pulse(RING_COLOR, time)
   ```

   The message goes away. The strip is blue, and the ring fades between white and dark. If the message says that there is no section named `ring`, use one of the names that it lists.
3. In the line that starts with `RING_COLOR`, change the last `255` to `0`. The ring turns yellow. The three numbers are red, green and blue, from 0 to 255.
4. Pick three numbers that you like. The ring shows your color.
5. Under **Alliance**, pick **Red**. The rest of the strip turns red, and the ring keeps your color.
6. Pick **Unknown**. The rest of the strip turns a dim white. This is what shows until the robot knows its alliance.
7. Change the first line, so it says what your pattern does now. The strip stays the same.

[Write a pattern](../README.md#write-a-pattern) lists everything else that a pattern can do, such as `chase` and `rainbow`.

If you see a message about the limit, the strip is too bright, so it gets dimmed. [The limits](../README.md#the-limits) says how to use less.

### Make a mistake on purpose

Everyone makes mistakes in code. See what one looks like, so you know what to do.

1. Delete the `)` at the end of the last line. The strip shows only the alliance color. Above it, you see `The TELEOP pattern has a mistake on line 8 of teleop.py.` and `A bracket on this line is never closed.`
2. Put the `)` back. The message goes away, and your pattern shows again.

## Hand it in

Your change is only in your browser so far. It is a **draft**. Now you propose it to your team, with a **pull request**. That is a page on GitHub where people look at a change before it goes into the repo.

1. In the same browser, open [GitHub](https://github.com/login) in a new tab. You see a page to sign in. If you are signed in already, you see your home page.
2. Sign in, if you aren't yet. You see your GitHub home page.
3. Go back to the simulator's tab. You see your pattern.
4. Click in the box with your pattern. You see the cursor blink in it.
5. Press Ctrl+A, or Command+A on a Mac. The whole pattern is marked.
6. Press Ctrl+C, or Command+C on a Mac. This copies it, and nothing changes on the page.
7. Click **Open teleop.py on GitHub (new tab)**. You see the team's version of the file, on GitHub.
8. Click the pencil button above the file. The file opens in an editor.

   You may see a page that says you need a fork first. A **fork** is your own copy of the repo. Click **Fork this repository**, and then the editor opens. This is normal if you can't change the team's repo yourself.
9. Click in the text. You see the cursor blink in it.
10. Press Ctrl+A, or Command+A on a Mac. The whole file is marked.
11. Press Ctrl+V, or Command+V on a Mac. You see only your own pattern.
12. Click **Commit changes...** above the editor. A small window opens.
13. In **Commit message**, write what you changed, such as `Add a yellow ring to TELEOP`. You see your message in the box.

    Everyone on the internet can read it, so don't write names or your team's plans. If GitHub lets you choose an email address too, pick the one that ends in `noreply.github.com`. It hides your real address.
14. If the window asks where to commit, pick the choice that makes a new branch and starts a pull request. You see that this choice is marked. A **branch** is a separate line of changes. With a fork, there is no such question.
15. Click **Propose changes**. You see a page that compares your version with the team's. Red lines go away, and green lines are new.
16. If you see no box for a description yet, click **Create pull request**. Now you see boxes for a title and a description.
17. In the description, write what people should see on the strip, and for which alliance. You see your text in the box.
18. Click **Create pull request** under the description. You see the page of your pull request, with a number such as `#12`.

You have handed in your first pattern.

## What happens next

You see all of this on the page of your pull request:

- **The checks run.** They are named `Check the season` and `Run all tests`, and they take a few minutes. A green mark means that all is well. On your first pull request, they can wait until a mentor allows them.
- **A preview link appears,** if your repo has a simulator site. It opens the simulator with your change in it. With a fork, a mentor may have to allow this too.
- **A student lead or a mentor looks at your pattern.** They approve it, or they write what to change.
- **They merge it.** Your pattern is now in the team's repo, and the simulator's site gets it a few minutes later. It gets to the robot with the next [deploy](deploy.md).

### If you have to change something

Don't make a second pull request. Change the one that you have.

1. On the page of your pull request, click `Check the season` if it has a red mark. You see a log. Near its end, each `Problem` names the file, the line and what to do.
2. Go back to the simulator. You see your draft.
3. Fix your pattern there. You see the result on the strip.
4. Copy the whole pattern again, as in steps 4 to 6 of [Hand it in](#hand-it-in). Nothing changes on the page.
5. On the page of your pull request, click **Files changed**. You see your file.
6. Click the button with three dots next to the file's name. You see a menu.
7. Click **Edit file**. The editor opens.
8. Replace everything in it with your new pattern. You see only your own pattern.
9. Click **Commit changes...**. The small window opens again.
10. Click **Commit changes**. The checks start again on the same pull request.

If you don't understand a problem, ask in a comment on the pull request. A student lead or a mentor can see the same page.
