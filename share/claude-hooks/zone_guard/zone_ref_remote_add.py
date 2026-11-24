from zone_guard.zone_ref_words import zone_ref_words

# `git remote add -h` (git 2.56): its long options, and those that take the next word as their value (--mirror's
# value is only ever attached: `--mirror=fetch`).
_LONGS = "fetch tags track master mirror"
_VALUED = "track master"


def zone_ref_remote_add(rest):
    """The word refused when `git remote` with the words `rest` adds a mirror remote, else None: `git remote add
    --mirror` or `--mirror=fetch` writes remote.<name>.fetch = +refs/*:refs/*, whose destination holds every zone ref,
    and `--mirror=push` sets remote.<name>.mirror true (every ref pushed). Judged when it is set, as `git config`
    is (zone_ref_move's _config_set), since a fetch later on the same line reads no such config yet."""
    opts, names = zone_ref_words(rest, "tm", _LONGS, _VALUED)
    if names[:1] != ["add"]:
        return None
    return next((option + (f"={value}" if value else "") for option, value in opts if option == "--mirror"), None)
