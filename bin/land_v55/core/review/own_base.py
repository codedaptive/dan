# own_base: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def own_base(team: Team, tree, tip: str = "HEAD") -> str:
    """The newest commit the tree shares with landed work: everything after it is the work order's own. A tree cut
    before a team's move holds the old integration (now landing or its archive), and a fix tree may have merged
    landing (Orc #3812): both are measured from what they hold, never from today's integration. When the tree meets
    landed work at incomparable bases (a criss-cross: it merged work that landing then merged with integration), it
    returns a commit merging those bases, which the tree does not hold, and records it in MERGED_BASES so
    changed_files diffs it two-dot (D473). Bases that conflict cannot be merged; then it returns the loop's
    answer: a base is kept only when the one held is its ancestor, so of incomparable bases the first found."""
    best = None
    try:
        refs = landed_refs(team, tree)
        for ref in refs:
            found = git(tree, "merge-base", tip, ref, check=False)
            commit = (getattr(found, "stdout", "") or "").strip()
            if found.returncode or not commit:
                continue
            if best is None or git(tree, "merge-base", "--is-ancestor", best, commit, check=False).returncode == 0:
                best = commit
        merged = merged_base(lambda *a, env=None: git(tree, *a, check=False, env=env), tip, refs)
        if merged:
            MERGED_BASES.add(merged)
    except OSError:                     # no tree to read: measure from integration
        return team.integration
    return merged or best or team.integration
