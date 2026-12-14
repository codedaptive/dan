from dan.hooks.zone_guard.zone_ref_words import zone_ref_words

# `git history -h` (git 2.56, drop, fixup, reword and split): its long options, and those that take a value.
_LONGS = "dry-run update-refs empty reedit-message"
_VALUED = "update-refs empty"


def zone_ref_history(rest):
    """The word refused when `git history` with the words `rest` rewrites branches, else None. Its default
    `--update-refs=branches` rewrites every branch that holds the commit, zone/* included; --dry-run updates nothing
    and `--update-refs=head` only HEAD's branch (a checked-out zone branch is a named limit of zone_ref_move). The
    last --update-refs counts; the refusal names it as `--update-refs=<its value>`."""
    opts, _ = zone_ref_words(rest, "", _LONGS, _VALUED)
    if any(option == "--dry-run" for option, _ in opts):
        return None
    refs = next((value for option, value in reversed(opts) if option == "--update-refs"), None) or "branches"
    return None if refs == "head" else f"--update-refs={refs}"
