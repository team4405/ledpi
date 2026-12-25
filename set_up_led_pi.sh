#!/usr/bin/env bash
# Sets up an LED Pi. docs/set-up-led-pi.md lists every step. Running it again is safe: it
# does only what is still missing, and it puts this copy of the code on the LED Pi.
#
# It leaves this in /opt/ledpi:
#
#     packages/ID/    the Python packages, for one version of requirements-led-pi.txt
#     releases/ID/    one version of the code, with a link .venv to its packages
#     current         a link to the version that runs
#
# A folder there is always complete, because it gets its name last. The program starts as
# root, so only root may write there. When the strip has started, the program becomes the
# user ledpi-program, who can't log in and owns nothing.
set -euo pipefail
umask 022

usage="Run this on the LED Pi, from a folder with the whole repo in it:
    sudo bash set_up_led_pi.sh"

# What the LED Pi needs from this repo. The Python packages are in requirements-led-pi.txt.
code=(engine led_pi season run_leds.py requirements-led-pi.txt)

# What it needs from Raspberry Pi OS. A C compiler and Python's headers compile the package
# for the strip. The package that talks to the robot needs libatomic1.
system_packages=(gcc libc6-dev python3-dev python3-venv libatomic1)

# led_pi/root.py has this name too.
program_user=ledpi-program

write_the_card="Write the SD card again, with Raspberry Pi OS Lite (64-bit)."

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
root=${LED_PI_ROOT:-}  # The tests put a pretend LED Pi in this folder.
opt=$root/opt/ledpi
config=$root/boot/firmware/config.txt
restart_needed=$root/run/ledpi-restart-needed  # A restart removes everything in /run.
changing=""  # Not empty while the LED Pi is only partly set up.

say() {
  printf '%s\n' "$@"
}

stop() {
  printf '%s\n' "$@" >&2
  exit 1
}

# The script calls this when it ends for any reason, such as a problem or Ctrl+C.
# shellcheck disable=SC2317  # It is reachable: the trap in main calls it.
finish() {
  if [[ -n $changing ]]; then
    remove_unfinished
    say "" "The setup isn't finished. If there is a problem above, look at that first." \
      "Run the same command again to go on." >&2
  fi
}

# Only the run that has the lock may do this.
remove_unfinished() {
  rm -rf -- "$opt"/*/.new.* "$opt/.new.current" "$config.new"
}

# Each check stops the script with one message. None of them changes anything.
check_system() {
  if [[ $(uname -s) != Linux ]] || ! grep -aqs "Raspberry Pi" "$root/proc/device-tree/model"; then
    stop "This isn't a Raspberry Pi. Run this script on the LED Pi, not on your laptop."
  fi

  local PRETTY_NAME="an unknown system" VERSION_CODENAME=""
  # shellcheck source=/dev/null
  if [[ -r $root/etc/os-release ]]; then . "$root/etc/os-release"; fi
  if [[ $VERSION_CODENAME != trixie ]]; then
    stop "This script needs a Raspberry Pi OS that is made from Debian 13 (trixie)." \
      "This is $PRETTY_NAME." "$write_the_card"
  fi
  if [[ $(dpkg --print-architecture) != arm64 ]]; then
    stop "This system is 32-bit, and the LED Pi needs a 64-bit one." "$write_the_card"
  fi
  if [[ ! -f $config ]]; then
    stop "This isn't Raspberry Pi OS, because it has no /boot/firmware/config.txt." "$write_the_card"
  fi
}

# Check the code in a folder. Allow only ordinary files and folders, because root would follow
# a link to any file on the LED Pi, and then everybody could read the copy.
check_code() {
  local name others
  for name in "${code[@]}"; do
    if [[ ! -e $1/$name ]]; then
      stop "There is no $name next to this script. The script needs the whole repo."
    fi
  done
  others=$(cd -- "$1" && find "${code[@]}" ! -type f ! -type d)
  if [[ -n $others ]]; then
    stop "The code has a link, or something else that isn't an ordinary file:" "$others" \
      "Replace it with an ordinary file, and run the script again."
  fi
}

# -B, because root must not leave files in someone's copy of the repo.
check_board() {
  local problem
  problem=$(python3 -I -B "$here/led_pi/board.py" "$root/proc/device-tree" 2>&1) || stop "$problem"
}

# After a mistake here, the program would never start. --foreground lets Ctrl+C through.
check_season() {
  local problem result=0
  problem=$(timeout --foreground --kill-after=5 30 python3 -I -B - "$1" 2>&1 <<'END'
import sys

sys.path.append(sys.argv[1])  # Last, so the files that come with Python win.
from led_pi.start import load_or_stop

load_or_stop(f"{sys.argv[1]}/season")
END
  ) || result=$?
  if ((result == 124 || result == 137)); then  # 137 if it didn't stop when timeout asked it to.
    stop "The LEDs can't start." \
      "Reading the season takes too long. Look for a loop that never ends in the files in season."
  fi
  if ((result)); then stop "$problem"; fi
}

check_rights() {
  if [[ $(id -u) != 0 ]]; then
    stop "This script changes the system, so it has to start with sudo:" "    sudo bash $0"
  fi
}

find_packages_id() {
  packages_id=$(sha256sum <"$1/requirements-led-pi.txt" | cut -c 1-12)
}

# Find the system packages that aren't installed yet.
find_missing() {
  missing=()
  local name status
  for name in "${system_packages[@]}"; do
    status=$(dpkg-query --show --showformat='${db:Status-Abbrev}' "$name" 2>/dev/null) || status=""
    if [[ $status != ?i* ]]; then missing+=("$name"); fi
  done
}

check_internet() {
  if ((!${#missing[@]})) && [[ -d $opt/packages/$packages_id ]]; then
    return  # There is nothing to download.
  fi
  if ! curl --silent --show-error --fail --max-time 20 --output /dev/null https://pypi.org/simple/pip/; then
    stop "The LED Pi needs internet for this script, and it can't reach https://pypi.org." \
      "Connect it to a network with internet, and run the script again."
  fi
}

# Let only one run change the system. The lock ends with this script and all that it started.
take_lock() {
  exec 9>"$root/run/ledpi-setup.lock"
  if ! flock --nonblock 9; then
    stop "This script is already running, perhaps from a connection that you lost." \
      "Wait a few minutes, and run the same command again."
  fi
}

# Make root's own copy of the code. After this, nothing reads the folder of the person again,
# because they could change a file there, or make it a link, after a check.
copy_code() {
  copy=$(mktemp -d "$opt/releases/.new.XXXXXX")  # Only root can read this folder.
  (
    cd -- "$here"
    # Read the files with the rights of the person who owns the folder. If something becomes a
    # link during the copy, it can't show them more than they may read anyway.
    owner=$(python3 -I -c "import os; print('--reuid=%d --regid=%d' % os.stat('.')[4:6])")
    read -ra owner <<<"$owner"
    setpriv "${owner[@]}" --clear-groups tar -cf - "${code[@]}"
  ) | tar -C "$copy" -xf - --no-same-owner --no-same-permissions
  # Python would use these in place of the code, even if they are old.
  find "$copy" -name __pycache__ -prune -exec rm -rf -- {} +
  # Again, because someone could have changed the files since the first checks.
  check_code "$copy"
  check_season "$copy"
  find_packages_id "$copy"
}

install_system_packages() {
  if ((!${#missing[@]})); then return; fi
  say "Installing from Raspberry Pi OS: ${missing[*]}"
  export DEBIAN_FRONTEND=noninteractive
  local options=(--yes -o DPkg::Lock::Timeout=300 -o APT::Update::Error-Mode=any)
  # Finish what an earlier run may have left. If there is a problem, apt-get says so.
  dpkg --configure -a || true
  apt-get "${options[@]}" update
  apt-get "${options[@]}" --fix-broken --no-remove --no-install-recommends install "${missing[@]}"
}

# Put the Python packages in a folder of their own. The checksums in requirements-led-pi.txt
# make sure that every LED Pi gets the same ones.
install_python_packages() {
  if [[ -d $opt/packages/$packages_id ]]; then return; fi
  say "Installing the Python packages. This takes a few minutes."
  local folder python
  folder=$(mktemp -d "$opt/packages/.new.XXXXXX")
  python=$folder/bin/python
  # No settings of the system's own pip, because they can add another place to look.
  export PIP_CONFIG_FILE=/dev/null PIP_DISABLE_PIP_VERSION_CHECK=1
  local options=(--no-cache-dir --require-hashes --root-user-action=ignore)
  python3 -m venv "$folder"
  # pip would get the newest setuptools by itself, so install ours first.
  sed -n '/^setuptools==/,/--hash=/p' "$copy/requirements-led-pi.txt" |
    "$python" -m pip install "${options[@]}" --requirement /dev/stdin
  "$python" -m pip install "${options[@]}" --no-build-isolation \
    --requirement "$copy/requirements-led-pi.txt"
  "$python" -c "import ntcore, rpi_ws281x"
  finish_folder "$folder" "$opt/packages/$packages_id"
}

install_code() {
  local id
  id=$(cd -- "$copy" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum |
    sha256sum | cut -c 1-12)
  ln -s "../../packages/$packages_id" "$copy/.venv"
  if [[ -d $opt/releases/$id ]]; then
    rm -rf -- "$copy"
  else
    finish_folder "$copy" "$opt/releases/$id"
  fi
  ln -sfn "releases/$id" "$opt/.new.current"
  # This changes the link in one step. ln would remove the old one first.
  python3 -c "import os, sys; os.replace(*sys.argv[1:])" "$opt/.new.current" "$opt/current"
}

# Give a complete folder its name. Everybody may read it, and only root may write.
finish_folder() {
  chmod -R u=rwX,go=rX "$1"
  sync  # So the name is never on the card before the files are.
  mv -- "$1" "$2"
}

make_program_user() {
  if id "$program_user" >/dev/null 2>&1; then return; fi
  useradd --system --user-group --no-create-home --home-dir /nonexistent \
    --shell /usr/sbin/nologin "$program_user"
}

# The strip uses the same hardware as the analog audio. The system reads config.txt only when
# it starts, so a change needs a restart.
turn_off_audio() {
  awk '
    BEGIN { for_all = 1 }
    # A line such as [pi4] says that the next lines are only for some boards.
    /^[[:space:]]*\[/ { for_all = /^[[:space:]]*\[all\]/ }
    /^[[:space:]]*dtparam=(.*,)?audio=/ {
      sub(/audio=[^,[:space:]]*/, "audio=off")
      if (for_all) is_off = 1
    }
    { print }
    END {
      if (!is_off) {
        print "\n[all]\n# The strip uses the same hardware as the analog audio."
        print "dtparam=audio=off"
      }
    }' "$config" >"$config.new"
  if ! cmp -s "$config" "$config.new"; then
    touch "$restart_needed"
    sync
    mv -- "$config.new" "$config"
  fi
  rm -f -- "$config.new"
}

install_service() {
  install -m 644 "$opt/current/led_pi/ledpi.service" "$root/etc/systemd/system/ledpi.service"
  systemctl daemon-reload
  systemctl enable ledpi.service
}

start_program() {
  if [[ -e $restart_needed ]]; then
    say "" "The LED Pi is set up. Restart it now, and the program starts by itself:" "    sudo reboot"
    return
  fi
  say "Starting the program."
  systemctl restart ledpi.service
  sleep 5  # Time for a program that can't start to stop at least once.
  local state
  state=$(systemctl show --property=ActiveState --property=NRestarts ledpi.service)
  if [[ $state != *ActiveState=active* || $state != *NRestarts=0* ]]; then
    journalctl --unit=ledpi.service --lines=20 --output=cat --no-pager >&2 || true
    stop "" "The LED Pi is set up, but the program doesn't keep running. Its last messages are above."
  fi
  say "" "The LED Pi is set up, and the program is running."
}

main() {
  if (($#)); then
    case $1 in
      -h | --help) printf '%s\n' "$usage"; exit ;;
      *) printf '%s\n' "This script has no option $1." "$usage" >&2; exit 2 ;;
    esac
  fi
  # Python looks for its files in the current folder too. Anyone could put one in theirs, and
  # root would run it. Only root can write in this one.
  cd /
  check_system
  check_code "$here"
  check_board
  check_season "$here"
  check_rights
  find_missing
  find_packages_id "$here"
  check_internet

  take_lock
  changing=yes
  trap finish EXIT
  trap 'exit 130' INT TERM HUP
  mkdir -p "$opt/packages" "$opt/releases"
  remove_unfinished  # From a run that couldn't clean up.
  copy_code
  install_system_packages
  install_python_packages
  make_program_user
  install_code
  turn_off_audio
  install_service
  sync
  changing=""
  start_program
  exit  # Now, so Bash doesn't read lines that someone added to this file meanwhile.
}

main "$@"
