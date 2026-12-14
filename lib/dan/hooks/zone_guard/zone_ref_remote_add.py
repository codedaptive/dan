from dan.hooks.zone_guard.configured_remote_move import configured_remote_move
from dan.hooks.zone_guard.zone_ref_words import zone_ref_words

# `git remote add -h` (git 2.56): its long options, and those that take the next word as their value (--mirror's
# value is only ever attached: `--mirror=fetch`).
_LONGS = "fetch tags track master mirror"
_VALUED = "track master"


def zone_ref_remote_add(ctx, rest, where):
    """The word refused when `git remote` with the words `rest` adds a remote that writes a zone ref, else None:
    `git remote add --mirror` or `--mirror=fetch` writes remote.<name>.fetch = +refs/*:refs/*, whose destination holds
    every zone ref, and `--mirror=push` sets remote.<name>.mirror true (every ref pushed). Judged when it is set, as
    `git config` is (zone_ref_move's _config_set), since a fetch later on the same line reads no such config yet.
    `add -f` (--fetch) fetches the new remote at once, so it is judged as a fetch reads config
    (configured_remote_move, `where` its (folder, args, prefix, alias extras)): the new remote's default
    `+refs/heads/*:refs/remotes/<name>/*` passes, a `-c remote.<name>.fetch` with a zone destination does not."""
    opts, names = zone_ref_words(rest, "tm", _LONGS, _VALUED)
    if names[:1] != ["add"]:
        return None
    mirror = next((option + (f"={value}" if value else "") for option, value in opts if option == "--mirror"), None)
    if mirror or not any(option in ("f", "--fetch") for option, _ in opts):
        return mirror
    return configured_remote_move(ctx, "fetch", *where)
