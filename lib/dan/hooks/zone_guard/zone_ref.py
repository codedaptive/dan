from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

_ZONE_PREFIXES = ("refs/heads/zone/", "heads/zone/", "zone/")
# git reads `*`, `?` and `[` in a refspec as its own globs (judged below), so they alone leave the ref readable.
_GIT_GLOBS = str.maketrans("", "", "*?[]")


def zone_ref(word: str) -> bool:
    """True when the ref or refspec `word` names a zone branch, or may: read case-insensitively, without a leading `+`
    (a forced refspec), its destination (the part after the last `:`), and without a `refs/heads/` or `heads/`
    prefix, what is left starts with `zone/`. `zone-x` and `notzone/x` are not zone refs. A destination holding a
    glob (`*`, `?` or `[`) is a zone ref when it can match one: git's refspec `*` matches across `/`, so
    `refs/heads/*` and `refs/*` can, `refs/remotes/origin/*` cannot. Its part before the first glob character is
    compared with the zone prefixes; whatever follows that character is taken to match anything. A word the shell
    rewrites before git sees it is taken as one too, its ref unknown to the hook (shell_rewrites, git's globs aside):
    `$` or a backtick, a brace pair the shell expands (`{zone/x,main}`, `{z,}one/x`; git's own `HEAD@{1}` is left
    alone) or a leading `=`, anywhere in the word (an expansion may also bring a `:`), or a destination starting
    with `~` (the shell expands a word's leading `~` to a home folder; one after the `+` or the `:` is taken the
    same way)."""
    if shell_rewrites(word.translate(_GIT_GLOBS)):
        return True
    name = word.removeprefix("+").rpartition(":")[2].lower()
    if name.startswith("~"):
        return True
    glob = next((k for k, char in enumerate(name) if char in "*?["), None)
    if glob is not None:
        head = name[:glob]
        return any(head.startswith(prefix) or prefix.startswith(head) for prefix in _ZONE_PREFIXES)
    return name.startswith(_ZONE_PREFIXES)
