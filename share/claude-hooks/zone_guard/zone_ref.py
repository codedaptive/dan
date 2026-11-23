_ZONE_PREFIXES = ("refs/heads/zone/", "heads/zone/", "zone/")


def zone_ref(word: str) -> bool:
    """True when the ref or refspec `word` names a zone branch, or may: read case-insensitively, without a leading `+`
    (a forced refspec), its destination (the part after the last `:`), and without a `refs/heads/` or `heads/`
    prefix, what is left starts with `zone/`. `zone-x` and `notzone/x` are not zone refs. A destination holding a
    glob (`*`, `?` or `[`) is a zone ref when it can match one: git's refspec `*` matches across `/`, so
    `refs/heads/*` and `refs/*` can, `refs/remotes/origin/*` cannot. Its part before the first glob character is
    compared with the zone prefixes; whatever follows that character is taken to match anything. A word the shell
    expands before git sees it is taken as one too, its ref unknown to the hook: `$` or a backtick anywhere (an
    expansion may also bring a `:`), or a destination starting with `~` (the shell expands a word's leading `~` to
    a home folder; one after the `+` or the `:` is taken the same way)."""
    if "$" in word or "`" in word:
        return True
    name = word.removeprefix("+").rpartition(":")[2].lower()
    if name.startswith("~"):
        return True
    glob = next((k for k, char in enumerate(name) if char in "*?["), None)
    if glob is not None:
        head = name[:glob]
        return any(head.startswith(prefix) or prefix.startswith(head) for prefix in _ZONE_PREFIXES)
    return name.startswith(_ZONE_PREFIXES)
