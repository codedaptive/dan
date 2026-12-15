"""History for landing reviews."""
from dan.landing.shared.commands import git, out
from dan.ports.landing import LandingPorts

LANDED_ARCHIVES = "refs/archive/landing*"      # a copy of landing kept before a history rewrite is landed work too


def landed_refs(team, cwd, *, ports: LandingPorts) -> list[str]:
    """landing, integration and every archived copy of landing: whatever is reachable from them is not a work
    order's own (moot, 2026-11-11: landing's messages were rewritten, so trees cut before the rewrite hold the old
    hashes, which only the archive keeps)."""
    archived = []
    try:
        found = git(ports, cwd, "for-each-ref", "--format=%(refname)", LANDED_ARCHIVES, check=False)
        if found.returncode == 0:
            archived = (getattr(found, "stdout", "") or "").split()
    except OSError:                     # no such folder: nothing archived to exclude
        pass
    return [f"refs/heads/{team.landing}", f"refs/heads/{team.integration}", *archived]


def own_base(team, tree, tip: str = "HEAD", *, ports: LandingPorts) -> str:
    """The newest commit the tree shares with landed work: everything after it is the work order's own. A tree cut
    before a team's move holds the old integration (now landing or its archive), and a fix tree may have merged
    landing (Orc #3812): both are measured from what they hold, never from today's integration. When the tree meets
    landed work at incomparable bases (a criss-cross: it merged work that landing then merged with integration), it
    returns a commit merging those bases, which the tree does not hold, and records it in MERGED_BASES so
    changed_files diffs it two-dot (D473). Bases that conflict cannot be merged; then it returns the loop's
    answer: a base is kept only when the one held is its ancestor, so of incomparable bases the first found."""
    best = None
    try:
        refs = landed_refs(team, tree, ports=ports)
        for ref in refs:
            found = git(ports, tree, "merge-base", tip, ref, check=False)
            commit = (getattr(found, "stdout", "") or "").strip()
            if found.returncode or not commit:
                continue
            if best is None or git(ports, tree, "merge-base", "--is-ancestor", best, commit, check=False).returncode == 0:
                best = commit
        merged = ports.merged_base(lambda *a, env=None: git(ports, tree, *a, check=False, env=env), tip, refs)
        if merged:
            ports.merged_bases.add(merged)
    except OSError:                     # no tree to read: measure from integration
        return team.integration
    return merged or best or team.integration


def review_range(team, tip: str, seen: list[str], *, ports: LandingPorts) -> list[str]:
    return out(ports, team.repo, "rev-list", "--no-merges", tip, "--not", *landed_refs(team, team.repo, ports=ports), *seen).splitlines()


def partner_tips(rec: dict, members: list[dict] | None) -> list[str]:
    """The tips of rec's landing-set partners: every member but rec itself."""
    return [m["tip"] for m in members or [] if m["wo"] != rec["wo"]]


def _first_parent_commits(team, tip: str, *, ports: LandingPorts) -> set[str]:
    return set(out(ports, team.repo, "rev-list", "--first-parent", tip, "--not", *landed_refs(team, team.repo, ports=ports)).splitlines())


def _clean_auto_merge(team, merge: str, *, ports: LandingPorts) -> bool:
    """True when merge has two parents and its tree is exactly what git merges them to without conflict."""
    parents = out(ports, team.repo, "rev-list", "--parents", "-n1", merge).split()[1:]
    if len(parents) != 2:
        return False
    merged = git(ports, team.repo, "merge-tree", "--write-tree", *parents, check=False)
    return merged.returncode == 0 and \
        merged.stdout.splitlines()[0] == out(ports, team.repo, "rev-parse", f"{merge}^{{tree}}")


def own_commits(team, tip: str, partner_tips: list[str], seen: list[str], *, ports: LandingPorts) -> list[str]:
    """A work order's own unseen commits at tip. Alone, its review_range. In a landing set, a commit on some
    partner's own first-parent chain and not on tip's is the partner's and drops out; every other commit stays,
    plus each merge commit that carries a hand-made difference, so an edit made while merging a partner is still
    the work order's. A merge carries one when some file in it differs from that file in each of its parents and,
    for a two-parent merge, its tree differs from the parents' clean merge-tree result or the parents conflict. A
    clean auto-merge, even of one file both parents changed, counts for nothing. The chain rule never drops a merge
    both chains share (a partner fast-forwarded onto it); like every merge, it counts only by that rule. A
    fast-forward onto a partner's tip puts the partner's chain on tip's own, so git cannot tell the two apart and
    those commits stay the work order's: a --no-ff merge is the remedy."""
    if not partner_tips:
        return review_range(team, tip, seen, ports=ports)
    theirs = set().union(*(_first_parent_commits(team, partner, ports=ports) for partner in partner_tips)) \
        - _first_parent_commits(team, tip, ports=ports)
    merges = out(ports, team.repo, "rev-list", "--merges", tip, "--not", *landed_refs(team, team.repo, ports=ports), *seen).splitlines()
    return [commit for commit in review_range(team, tip, seen, ports=ports) if commit not in theirs] + \
        [merge for merge in merges if merge not in theirs and
         out(ports, team.repo, "diff-tree", "-c", "--no-commit-id", "--name-only", "-r", merge) and
         not _clean_auto_merge(team, merge, ports=ports)]


def review_files(team, commits: list[str], *, ports: LandingPorts) -> list[str]:
    """The files the commits change; for a merge commit (-c), only those that differ from every parent, so what
    it takes unchanged from one parent is left out."""
    return list(dict.fromkeys(file for commit in commits for file in
                             out(ports, team.repo, "diff-tree", "-c", "--root", "--no-commit-id", "--name-only", "-r",
                                 commit).splitlines()))


def commit_times(team, commits: list[str], *, ports: LandingPorts) -> dict[str, int]:
    """Each commit's committer time, in seconds."""
    if not commits:
        return {}
    lines = out(ports, team.repo, "show", "-s", "--format=%H %ct", *commits).split()
    return {lines[i]: int(lines[i + 1]) for i in range(0, len(lines) - 1, 2)}
