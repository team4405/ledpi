# Put the code on the LED Pi

One command checks your copy of the code, puts it on the LED Pi and starts it. This is a **deploy**. It needs no internet. If the new version doesn't start, the last good version runs again.

**Nobody has used this on a real LED Pi yet.** The bench test will do that.

You need:

- an LED Pi that is [set up](set-up-led-pi.md);
- a laptop with a copy of this repo, and Python 3.10 or newer. Windows, Mac and Linux all work;
- the username and the password that you chose for the LED Pi. This guide calls the username `NAME`.

## Deploy

1. Connect the laptop to the same network as the LED Pi, such as the robot's.
2. Open a terminal in the repo's folder.
3. Type one command, with your own username in place of `NAME`.

   | Your computer | Command |
   | --- | --- |
   | Windows | `py deploy.py NAME@ledpi.local` |
   | Mac or Linux | `python3 deploy.py NAME@ledpi.local` |

4. Wait a few seconds for [the check](../README.md#check-your-season). You see `The season is safe to use.` If you see a problem, fix it and start again at step 3. Nothing was copied.
5. If it asks if you want to continue connecting, type `yes`. It asks this only the first time.
6. When you see `NAME@ledpi.local's password:`, type your password and press Enter. Nothing shows while you type.
7. If you see `[sudo] password for NAME:`, type the same password again.
8. Wait for `The new version runs.` The LEDs go dark for a moment before that.

It looks like this:

```text
Before: 1f0c2d3, ID 58aae478b0ec (2027-02-01, Make AIMING yellow)
New:    8b41e90, ID 188145e31903 (2027-02-03, Make READY brighter)
Starting the new version. The LEDs go dark for a moment.
The new version runs.
```

To deploy again, press the up arrow in the terminal. That brings back your last command.

The command never sees or keeps your password, and it doesn't keep your username. Don't write them in a file in this repo.

## Warnings

A warning doesn't stop the deploy, so you can still fix something quickly at an event.

| What you see | What it means |
| --- | --- |
| `This code has changes that aren't committed` | Nobody else has this version. The LED Pi marks it with `+ uncommitted changes`. Commit your changes later, so they don't get lost |
| `This commit isn't merged into main` | Nobody may have approved it yet. Without internet, the laptop knows only what it last downloaded. So you can also see this for a commit that was merged a short time ago |
| `This laptop has no git command` | The deploy works, but it can't tell which commit this is. GitHub Desktop doesn't add that command. To get it, install [Git](https://git-scm.com/downloads) |
| `This copy of the repo is a download` | The same. Use a clone in place of a downloaded ZIP file |

## See which version runs

You can ask the LED Pi at any time. This changes nothing. Add `--show-version` to the command:

| Your computer | Command |
| --- | --- |
| Windows | `py deploy.py NAME@ledpi.local --show-version` |
| Mac or Linux | `python3 deploy.py NAME@ledpi.local --show-version` |

```text
8b41e90 + uncommitted changes, ID 188145e31903 (2027-02-03, Make READY brighter)
The program is running.
```

- `8b41e90` is the start of the commit's name. The date and the title of that commit are at the end. GitHub shows the same ones.
- `+ uncommitted changes` means that the code had changes that aren't in that commit. `+ maybe uncommitted changes` means that the laptop couldn't tell.
- The ID is made from the code itself. Two LED Pis with the same ID have the same code and the same Python packages.

The program also writes its version in [its log](set-up-led-pi.md#see-the-first-pattern) each time it starts.

## If the new version doesn't start

The LED Pi keeps a new version only if the strip shows a frame within 50 seconds and the program still runs 5 seconds later. If not, it starts the last good version, and you see:

```text
The new version didn't start, so the last good version runs again:
```

If the program stops, this takes a few seconds. If it runs and never shows a frame, it takes about a minute.

The lines above it are the last messages of the new version. Look there for the file and the line. Fix it, and deploy again.

A pattern that crashes doesn't count as a failed start. [The fallback](../README.md#if-your-pattern-has-a-mistake) shows for that mode, and the other modes work.

## If the deploy ends early

The connection can drop, or you can press Ctrl+C. What happens then depends on the moment:

- **Before the LED Pi starts the new version:** nothing changes. It still has the version from before.
- **After that:** the LED Pi goes on by itself. It keeps the new version only if that one runs.

The laptop can't always tell which one it was. So wait 2 minutes, and [ask the LED Pi which version it has](#see-which-version-runs). It never stays without a version. If the LED Pi restarts in the middle, the last good version starts.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `This laptop can't connect to the LED Pi` | Check that the LED Pi is on, and that both are on the same network. If the line above says that it can't find `ledpi.local`, use the LED Pi's address in place of that name. A mentor can find it |
| `Permission denied` | Try the username and the password again |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | This is normal if you replaced an LED Pi or wrote its card again. Type `ssh-keygen -R ledpi.local`, then deploy again |
| `This laptop has no ssh command` | On Windows, open **Settings**, search for "optional features" and add **OpenSSH Client**. Then open a new terminal |
| `This version needs other Python packages` | Connect the LED Pi to the internet and [run the setup script again](set-up-led-pi.md#run-the-script-again). Then deploy again |
| `isn't set up as an LED Pi yet` | [Set it up](set-up-led-pi.md) first. Also check that the address isn't the one of another Raspberry Pi |
| `The LED Pi has to restart first` | Turn it off and on again, wait a minute, and deploy again |
| `A setup or a deploy is already running` | Wait 2 minutes, and deploy again |
| `the version from before doesn't run either` | Ask a mentor. The [setup guide](set-up-led-pi.md#if-something-goes-wrong) has more commands |
