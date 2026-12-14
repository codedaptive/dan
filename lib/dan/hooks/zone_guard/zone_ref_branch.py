from dan.hooks.zone_guard.zone_ref import zone_ref
from dan.hooks.zone_guard.zone_ref_words import zone_ref_words

# git branch's long options (`git branch -h`, git 2.56), for long_option's abbreviations (--forc is --force).
_LONGS = """
verbose quiet track set-upstream-to unset-upstream color remotes contains no-contains abbrev all delete move
omit-empty copy list show-current create-reflog edit-description delete-merged dry-run force merged no-merged forked
column sort points-at ignore-case recurse-submodules format"""
_VALUED = "set-upstream-to contains no-contains delete-merged merged no-merged forked sort points-at format"
# Delete, move and copy: every name is checked (a copy's source too, though a copy only reads it). Force alone
# (-f) resets only the first name; the second is its start point, which it reads.
_EVERY = {"d", "D", "m", "M", "c", "C", "--delete", "--delete-merged", "--move", "--copy"}
_FORCE = {"f", "--force"}


def zone_ref_branch(rest):
    """The first zone ref (zone_ref) that `git branch` with the words `rest` would delete, move, copy onto or
    force-reset, else None. `git branch -f mine zone/x` names zone/x only as its start point."""
    opts, names = zone_ref_words(rest, "u", _LONGS, _VALUED)
    given = {option for option, _ in opts}
    if given & _EVERY:
        return next((name for name in names if zone_ref(name)), None)
    if given & _FORCE and names and zone_ref(names[0]):
        return names[0]
    return None
