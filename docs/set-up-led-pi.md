# Set up an LED Pi

These steps turn a new SD card into a working LED Pi. Use them for a new LED Pi, and to replace one that failed.

**Nobody has used these steps on a real LED Pi yet.** The bench test will do that.

It takes about 30 minutes, and most of that is waiting. The LED Pi needs internet while you do this. It needs none to run the LEDs.

You need:

- a Raspberry Pi 4 Model B. The package for the strip doesn't know the Raspberry Pi 5 and a few versions of the Raspberry Pi 4. The script checks this first, before it changes anything;
- a microSD card with at least 16 GB. Everything on it is erased;
- a laptop that can write the card;
- a network with internet, for the laptop and the LED Pi.

The strip isn't part of this guide. It is installed and tested in the bench test. You can do every step here without it.

## Write the card

Do this on the laptop.

1. Install [Raspberry Pi Imager](https://www.raspberrypi.com/software/) and open it. You see a list of devices.
2. Select **Raspberry Pi 4**, then **Next**. You see a list of systems.
3. Select **Raspberry Pi OS (other)**. You see more systems.
4. Select **Raspberry Pi OS Lite (64-bit)**, then **Next**. Don't pick one with "Legacy" or "32-bit" in its name. You see a list of cards and drives.
5. Put the SD card in the laptop. It appears in the list.
6. Select the card, then **Next**. Check its size, so you don't erase another drive. You see a page that asks for a hostname.
7. Type `ledpi` as the hostname, then select **Next**.
8. Under **Capital city**, pick your country's capital, even if you live somewhere else. In the US, that is **Washington, D.C. (United States)**. Imager then fills in the time zone and the keyboard. If your time zone is another one, change it. Then select **Next**.
9. Choose a username and a password for the LED Pi. The username can have small letters, numbers, `-` and `_`. Type the password twice, then select **Next**. Write them down somewhere safe. This guide calls the username `NAME`. Never put the login in this repo.
10. Type the name of your Wi-Fi next to **SSID**, and its password twice. Then select **Next**. If the LED Pi will use Ethernet, leave them empty.
11. Turn on **Enable SSH**, pick **Use password authentication**, then select **Next**. This lets you type commands on the LED Pi from the laptop.
12. Leave everything else as it is, and select **Next** until you see a summary.
13. Select **Write**. You see a warning that the card will be erased.
14. Select **I understand, erase and write**. Wait until Imager has written and checked the card. You see **Write complete!**
15. Select **Finish**, and take the card out of the laptop.

## Run the script

1. Put the card in the LED Pi.
2. If you didn't set up Wi-Fi, connect the LED Pi to your router with Ethernet.
3. Turn on the LED Pi. Wait about 3 minutes, because the first start takes longer.
4. Open a terminal on the laptop. It has to be on the same network as the LED Pi.
5. Type this, with your own username in place of `NAME`:

   ```sh
   ssh NAME@ledpi.local
   ```

   The first time, it asks if you want to continue connecting.
6. Type `yes`. It asks for the password.
7. Type the password that you chose, and press Enter. Nothing shows while you type. Then you see `NAME@ledpi`, and what you type now runs on the LED Pi.
8. Copy this line into the terminal and press Enter. It gets the newest code from GitHub and runs the script.

   ```sh
   curl -fsSL https://github.com/team4405/ledpi/archive/refs/heads/main.tar.gz | tar -xz && sudo bash ledpi-main/set_up_led_pi.sh
   ```

   In a season repo, change both names. For `ledpi-2027`, the line has `team4405/ledpi-2027` and `ledpi-2027-main`. If it says that the season has a mistake, see [If something goes wrong](#if-something-goes-wrong).
9. If it asks for a password, type the same one again. Then you see what the script installs. This takes a few minutes, and it ends with `The LED Pi is set up.`
10. If it also says to restart the LED Pi, type this. The connection closes.

    ```sh
    sudo reboot
    ```

## See the first pattern

1. Wait about a minute. If the strip is installed, it shows a slow white pulse. That is the no connection pattern, because there is no robot yet.
2. Connect to the LED Pi again:

   ```sh
   ssh NAME@ledpi.local
   ```

3. Look at what the program says:

   ```sh
   sudo journalctl -u ledpi
   ```

   You see the version of the code, then `Looking for the robot at` and the robot's address. This works without the strip too.
4. Press `q` to close that list.
5. Connect the LED Pi to the robot's network. When the robot sends a mode, the strip shows that mode's pattern.

The LED Pi is ready. The program starts every time the LED Pi turns on, and it starts again if it ever stops. To put your own changes on it, [deploy them](deploy.md).

## If something goes wrong

The script stops with a message that says what is wrong. Fix that, and run the same command again. It goes on where it stopped. The same is true if you press Ctrl+C or lose the connection.

| What you see | What to do |
| --- | --- |
| The laptop can't find `ledpi.local` | Wait 2 more minutes and try again. Check that both are on the same network. If it still fails, write the card again, and check the Wi-Fi name and password |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | This is normal if you replaced an LED Pi or wrote its card again. Type `ssh-keygen -R ledpi.local` on the laptop, then connect again |
| `Permission denied` after the password | Try the username and the password again. If you lost them, write the card again |
| `The LEDs can't start.` | The lines after it say what is wrong and in which file, such as `settings.py`. Fix the file on GitHub, then [run the script again](#run-the-script-again) |
| `A setup or a deploy is already running` | An earlier run is still busy, such as after a lost connection. Wait a few minutes and try again |
| The log doesn't say `Looking for the robot at` | Its last lines say why. If they are about a file, fix it on GitHub and [run the script again](#run-the-script-again). If they are about the strip or the board, ask a mentor |
| `The program doesn't keep running` | The same. The lines above it are the end of the log |
| `so the last good version runs again` | The code that you just downloaded doesn't start. The lines above say why. Fix it on GitHub and [run the script again](#run-the-script-again) |

These commands work on the LED Pi:

| Command | What it does |
| --- | --- |
| `sudo journalctl -u ledpi -f` | Shows what the program says, as it happens. Press Ctrl+C to end it. The LED Pi forgets these lines when it restarts |
| `sudo systemctl stop ledpi` | Stops the LEDs, until you start them again or the LED Pi restarts |
| `sudo systemctl start ledpi` | Starts the LEDs |
| `sudo /opt/ledpi/current/.venv/bin/python /opt/ledpi/current/run_leds.py --section-test` | Shows each section in its own color. Stop the LEDs first, and press Ctrl+C to end it |

## Run the script again

If you only want to change the code, [deploy it](deploy.md). That is quicker, and it needs no internet. Run the script again if a deploy tells you to, or if the setup didn't finish.

This is safe at any time. The script does only what is missing. It also puts the code that you just downloaded on the LED Pi, and starts it. If that code doesn't start, the last good version runs again. The LED Pi needs internet for this, to download the code.

1. Connect to the LED Pi with `ssh`, as before.
2. Remove the old download, so no old files stay in it:

   ```sh
   rm -r ledpi-main
   ```

   In a season repo, this name is another one too, such as `ledpi-2027-main`.

3. Run the line from [Run the script](#run-the-script) again. It ends by saying that the program is running.

## Is every LED Pi the same?

Two cards that you set up on different days, with the same code from GitHub, get:

- **exactly the same LED code,** with the same season;
- **exactly the same Python packages.** The script checks each one against a checksum in this repo, and stops if one is different;
- **the same release of the system,** which is Debian 13, and Python 3.13. The script stops on any other release.

These can differ, because the system's own servers keep only the newest fixes:

- small updates of the system, of Python and of the C compiler, such as Python 3.13.5 with one more fix;
- the date of the Raspberry Pi OS Lite that Imager writes. So far, the script has run only in a container made from the files of the one from 2026-12-24, and not on a real LED Pi yet.

To compare two LED Pis, type this on both:

```sh
readlink /opt/ledpi/current
```

You see `releases/` and an ID, which the script makes from the code, its commit and the list of Python packages. A deploy of the same commit gives the same ID. If the ID is the same on both, the LED code and the Python packages are the same. If it isn't, [run the script again](#run-the-script-again) on both.

The script installs only what is missing, and it never updates the whole system. If you need two LED Pis that match as closely as possible, set them up on the same day.
