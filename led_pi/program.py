"""Shows one frame after another on the strip, until someone stops the program."""

from time import monotonic, sleep

from engine import Engine
from led_pi.drawer import Drawer, Request
from led_pi.mode_list import find_version
from led_pi.ready import Ready

FRAMES_PER_SECOND = 50


class Connection:
    """Records when the robot comes and goes, and if its mode list isn't the same as ours."""

    def __init__(self, log, our_version):
        self._log = log
        self._our_version = our_version  # The version of the LED Pi's mode list.
        self._connected = False
        self._version = None  # The version that the robot sent last.

    def update(self, message):
        if message.connected and not self._connected:
            self._log.say("Connected to the robot.")
        if self._connected and not message.connected:
            self._log.say("The connection to the robot dropped. Trying again.")
        if message.mode_list_version and message.mode_list_version != self._version:
            self._compare(message.mode_list_version)
        self._connected = message.connected
        self._version = message.mode_list_version

    def _compare(self, version):
        if version == self._our_version:
            self._log.say("The robot has the same mode list.")
            return
        # Print it each time the robot connects. Otherwise, a warning that is still true would
        # stay away after someone tried to fix it.
        self._log.say(
            "Warning: the robot has another mode list. "
            f"Its version is {version!r}, and ours is {self._our_version!r}.\n"
            "A mode that is in both lists still shows its pattern.\n"
            "Put the newest version of this repo on the LED Pi, "
            "and copy its java/leds/LedMode.java into the robot code."
        )


def follow_robot(folder, season, robot, strip, log, stopping):
    """Show what the robot asks for."""
    ready = Ready(log)
    drawer = Drawer(folder, season, log)
    connection = Connection(log, find_version(season.modes))

    def draw(time, seconds):
        if drawer.has_drawn:  # Then the strip already shows a frame from the patterns' Python.
            ready.say()
        message = robot.read()
        connection.update(message)
        request = Request(message.mode, message.alliance, message.connected)
        return drawer.draw(request, time, seconds)

    try:
        _show_frames(draw, strip, stopping)
    finally:
        drawer.close()


def show_section_test(season, strip, stopping):
    """Show each section in its own color. This needs no robot."""
    colors = Engine(season).draw_section_test().colors
    _show_frames(lambda time, seconds: colors, strip, stopping)


def _show_frames(draw, strip, stopping):
    """Show frames until someone stops the program. After that, or after a crash, it is dark.

    draw: returns the colors for a time. It may take the seconds until the next frame.
    """
    started = monotonic()
    colors = []
    try:
        while not stopping:
            now = monotonic()
            next_frame = now + 1 / FRAMES_PER_SECOND
            colors = draw(now - started, next_frame - now)
            strip.show(colors)
            sleep(max(0, next_frame - monotonic()))
    finally:
        if colors:
            strip.show([(0, 0, 0)] * len(colors))
        strip.close()
