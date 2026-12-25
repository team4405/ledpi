#!/usr/bin/env bash
# Changes the version of the code that runs on the LED Pi. set_up_led_pi.sh starts this file,
# always from root's own copy.
set -euo pipefail
umask 022

usage="\
switch.sh link        Make the links that start the program with the system
switch.sh try ID      Start the version releases/ID. Keep it only if it runs
switch.sh end         After try: if that version wasn't kept, start the last good one again
switch.sh keep ID     From now on, run this version
switch.sh check       Say with the exit code if the program keeps running"

# While it tries a version, the link "current" still points to the last good one. What starts
# the new version is only a file in /run, and a restart removes everything there. So after a
# sudden restart in the middle, the last good version starts.
#
# "current" is also the only thing that changes when a version is kept, because the service in
# /etc is a link that goes through it. So the code and its service always belong together.

root=${LED_PI_ROOT:-}  # The tests put a pretend LED Pi in this folder.
opt=$root/opt/ledpi
service=$root/etc/systemd/system/ledpi.service
# systemd starts what has a link in this folder.
start_link=$root/etc/systemd/system/multi-user.target.wants/ledpi.service
# systemd uses a file in this folder in place of the one with the same name in /etc.
trial=$root/run/systemd/system.control/ledpi.service
log=$root/run/ledpi-switch.log  # What the program said, if the version wasn't kept.

# In seconds. The program gives its patterns' own Python 30 seconds to start, in
# LONGEST_START in led_pi/drawer.py. This has to be longer than that. It also has to leave
# 10 seconds for the old version to stop. The limits of ledpi-switch in set_up_led_pi.sh have
# to be longer than this one.
frame_limit=50

# Make a link in one step. ln would remove the old one first.
change_link() {
  ln -sfn "$1" "$3"
  python3 -I -c "import os, sys; os.replace(*sys.argv[1:])" "$3" "$2"
}

# Without these two links, the LEDs would stay dark after the next restart.
link() {
  # An LED Pi can still have a file here, from an older setup script. It is the same as the one
  # of the version that runs, so this changes nothing yet.
  local target=../../../opt/ledpi/current/led_pi/ledpi.service
  if [[ $(readlink "$service") != "$target" ]]; then
    change_link "$target" "$service" "$service.new"
  fi
  # "systemctl enable" would make a link into the folder of one version, and a later deploy
  # removes that folder.
  if [[ $(readlink "$start_link") != ../ledpi.service ]]; then
    mkdir -p "${start_link%/*}"
    change_link ../ledpi.service "$start_link" "$start_link.new"
    systemctl daemon-reload
  fi
  sync
}

# With Type=notify in ledpi.service, this waits until the strip shows the first frame. It
# fails if the program stops before that. The limit is for one that never gets there.
restart() {
  timeout "$frame_limit" systemctl restart ledpi.service
}

# A program can also stop just after it has started.
check() {
  sleep 5
  local state
  state=$(systemctl show --property=ActiveState --property=NRestarts ledpi.service)
  [[ $state == *ActiveState=active* && $state == *NRestarts=0* ]]
}

try() {
  mkdir -p "${trial%/*}"
  # The new version's own service, so a mistake in that file shows now too.
  sed "s|/opt/ledpi/current/|/opt/ledpi/releases/$1/|g" \
    "$opt/releases/$1/led_pi/ledpi.service" >"$trial"
  systemctl daemon-reload
  restart
  check
  keep "$1"
}

keep() {
  change_link "releases/$1" "$opt/current" "$opt/.new.current"
  rm -f -- "$trial"
  systemctl daemon-reload  # This doesn't touch the program that runs.
  sync
}

end() {
  if [[ ! -e $trial ]]; then return; fi
  journalctl --unit=ledpi.service --since="@$(date -r "$trial" +%s)" --lines=20 --output=cat \
    --no-pager >"$log" 2>&1 || true
  rm -f -- "$trial"
  systemctl daemon-reload
  restart
}

case ${1:-} in
  link) link ;;
  try) try "$2" ;;
  end) end ;;
  keep) keep "$2" ;;
  check) check ;;
  *) printf '%s\n' "$usage" >&2; exit 2 ;;
esac
