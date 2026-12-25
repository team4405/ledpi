"""The version of a mode list. The robot code has a copy of the list, which can be an old one."""

import json
from hashlib import sha256


def find_version(modes):
    """Return a short code for the names in a mode list. Another list gets another code.

    Only the names count, not their order. The robot sends a name, so the order changes nothing.
    """
    names = json.dumps(sorted(set(modes)))
    return sha256(names.encode()).hexdigest()[:8]
