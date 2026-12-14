from dan.hooks.zone_guard.zone_ref import zone_ref

# The values git reads as false for a boolean key (`git help config`, "Values"); a key with no `=` is true.
_FALSE = ("false", "no", "off", "0", "")


def remote_config_move(key, value):
    """True when the config key `key` (as written or as `git config --get-regexp` prints it) set to `value` (None for
    a key with no `=`) makes a fetch or push write a zone ref, or every branch: remote.<name>.fetch or
    remote.<name>.push whose refspec's destination is a zone ref (zone_ref, so `+refs/heads/*:refs/remotes/origin/*`
    passes and `+refs/heads/*:refs/heads/*` does not), remote.<name>.mirror true (a push then mirrors every ref), or
    push.default matching (a push with no refspec then writes every branch both sides have). Section and variable
    names are read case-insensitively, as git reads them."""
    section, _, rest = key.lower().partition(".")
    remote, _, variable = rest.rpartition(".")
    if section == "remote" and remote and variable in ("fetch", "push"):
        return value is not None and zone_ref(value)
    if section == "remote" and remote and variable == "mirror":
        return value is None or value.lower() not in _FALSE
    return key.lower() == "push.default" and value == "matching"
