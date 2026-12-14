from dan.hooks.zone_guard.zone_ref_words import zone_ref_words

# git config's long options (`git help config`, git 2.56) for long_option's abbreviations, those that take the next
# word as their value, and the ones that read or remove a key instead of setting it.
_LONGS = """
replace-all append comment all regexp url global system local worktree file blob value no-value fixed-value type bool
int bool-or-int path expiry-date no-type null name-only show-names no-show-names show-origin show-scope get-colorbool
includes no-includes default list get get-all get-regexp get-urlmatch get-color add unset unset-all rename-section
remove-section edit"""
_VALUED = "comment url file blob value type default"
_NOT_SET = {f"--{name}" for name in """
get get-all get-regexp get-urlmatch get-color get-colorbool unset unset-all rename-section remove-section list edit
""".split()}


def config_set(rest):
    """The key `git config` with the words `rest` sets and its value, as (KEY, VALUE) with KEY as written, else None:
    `git config [options] KEY VALUE` (any scope, --file, --add or --replace-all) or `git config set [options] KEY
    VALUE`. A read or removal (--get, --unset, ...) sets nothing."""
    opts, names = zone_ref_words(rest, "f", _LONGS, _VALUED)
    if any(option in _NOT_SET for option, _ in opts):
        return None
    if names[:1] == ["set"]:
        names = names[1:]
    return (names[0], names[1]) if len(names) >= 2 else None
