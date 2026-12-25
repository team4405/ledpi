"""Stops being root. Only the real strip's library needs root, and only when it starts."""

import os

NOBODY = 65534  # The user and the group that Linux keeps for programs that need no rights.


def stop_being_root(folder):
    """Become the user who owns this folder, for good. Do nothing if we aren't root.

    So the patterns and the network code run as an ordinary user. If root owns the folder,
    we become nobody.
    """
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return
    owner = os.stat(folder)
    os.setgroups([])
    os.setgid(owner.st_gid or NOBODY)
    os.setuid(owner.st_uid or NOBODY)  # Last, because an ordinary user can't do the others.
