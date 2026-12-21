from dan.hooks.zone_guard.zone_ref_words import zone_ref_words

_LONGS = """
replace-all append comment all regexp url global system local worktree file blob value no-value fixed-value type bool
int bool-or-int path expiry-date no-type null name-only show-names no-show-names show-origin show-scope get-colorbool
includes no-includes default list get get-all get-regexp get-urlmatch get-color add unset unset-all rename-section
remove-section edit"""
_VALUED = "comment url file blob value type default"


def config_words(rest: list[str]) -> tuple[set[str], list[str]]:
    opts, names = zone_ref_words(rest, "f", _LONGS, _VALUED)
    return {option for option, _ in opts}, names
