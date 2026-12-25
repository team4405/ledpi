"""Stops being root. Only the real strip's library needs root, and only when it starts."""

import os

# The user that set_up_led_pi.sh makes for this. It can't log in, and it owns nothing.
OWN_USER = "ledpi-program"

NOBODY = 65534  # The user and the group that Linux keeps for programs that need no rights.


def stop_being_root(folder):
    """Become an ordinary user, for good. Do nothing if we aren't root.

    So the patterns and the network code can't change the system. We become the user who
    owns this folder. On the LED Pi that is root, and then we become our own user. If there
    is no such user, we become nobody.
    """
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return
    owner = os.stat(folder)
    user, group = owner.st_uid, owner.st_gid
    if user == 0:
        user, group = _find_own_user()
    os.setgroups([])
    os.setgid(group or NOBODY)
    os.setuid(user or NOBODY)  # Last, because an ordinary user can't do the others.


def _find_own_user():
    import pwd  # Windows doesn't have it.

    try:
        found = pwd.getpwnam(OWN_USER)
    except KeyError:
        return NOBODY, NOBODY
    return found.pw_uid, found.pw_gid
