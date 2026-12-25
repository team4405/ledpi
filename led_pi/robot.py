"""Listens to the robot over NetworkTables."""

from typing import NamedTuple

import ntcore

from led_pi import topics

NAME = "LED Pi"  # What the robot's tools call us.

# How often the robot should send what has changed, in seconds. Without this, it is 0.1.
UPDATE_SECONDS = 0.02


class Message(NamedTuple):
    """What the robot says right now."""

    connected: bool
    mode: str | None = None  # None until the robot has sent one.
    alliance: str | None = None  # "red", "blue", or None when it isn't known yet.
    mode_list_version: str | None = None  # None until the robot has sent one.


class Robot:
    """The connection to the robot. It keeps trying by itself, in the background."""

    def __init__(self, address, port):
        self._network = ntcore.NetworkTableInstance.create()
        options = ntcore.PubSubOptions(periodic=UPDATE_SECONDS)
        self._mode, self._alliance, self._version = [
            self._network.getStringTopic(name).subscribe("", options)
            for name in (topics.MODE, topics.ALLIANCE, topics.MODE_LIST_VERSION)
        ]
        self._network.setServer(address, port)
        self._network.startClient4(NAME)

    def read(self):
        """Return the newest Message. It never waits.

        An old mode must never look like a new one. So without a connection, the message
        has nothing in it. NetworkTables also forgets the old values when the connection
        drops, so after that the mode is None until the robot sends one again.

        If the robot goes away without a word, NetworkTables notices in about a second.
        """
        if not self._network.isConnected():
            return Message(connected=False)
        alliance = self._alliance.get()
        return Message(
            connected=True,
            mode=self._mode.get() or None,
            alliance=alliance if alliance in ("red", "blue") else None,
            mode_list_version=self._version.get() or None,
        )

    def close(self):
        self._network.stopClient()
        ntcore.NetworkTableInstance.destroy(self._network)
