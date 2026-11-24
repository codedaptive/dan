from zone_guard.zone_ref_words import zone_ref_words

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


def zone_ref_config(rest):
    """The alias `git config` with the words `rest` sets, as (NAME, VALUE), else None: `git config [options]
    alias.NAME VALUE` (any scope, --file, --add or --replace-all) or `git config set [options] alias.NAME VALUE`,
    the key read case-insensitively. A read or removal (--get, --unset, ...) sets nothing."""
    opts, names = zone_ref_words(rest, "f", _LONGS, _VALUED)
    if any(option in _NOT_SET for option, _ in opts):
        return None
    if names[:1] == ["set"]:
        names = names[1:]
    if len(names) < 2 or not names[0].lower().startswith("alias."):
        return None
    return names[0][6:], names[1]
