from dan.hooks.zone_guard.zone_ref_words import zone_ref_words

# `git replay -h` (git 2.56): its long options, and those that take the next word as their value.
_LONGS = "contained onto advance revert ref ref-action linearize"
_VALUED = "onto advance revert ref ref-action"


def zone_ref_replay(rest):
    """The word refused when `git replay` with the words `rest` updates refs, else None. git 2.56 updates them unless
    the last --ref-action is `print`, and --contained (every branch in the range), --advance, --revert and --ref
    each name refs that can be zone/*, so any replay that updates is refused, as `--ref-action=<its action>`."""
    opts, _ = zone_ref_words(rest, "", _LONGS, _VALUED)
    action = next((value for option, value in reversed(opts) if option == "--ref-action"), None) or "update"
    return None if action == "print" else f"--ref-action={action}"
