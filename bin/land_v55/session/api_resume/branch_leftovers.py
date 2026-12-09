from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def branch_leftovers(t, team):
    """(here not allowed, GitHub not allowed, allowed but not mirrored, the three counts, backup behind) for
    branch-audit and patrol. Under [land] v55 the remote mirrors codeteam's own branches as refs/backup/<branch>
    (S-23), so their refs/heads copies are leftovers, and so is a backup whose branch is gone here (listed as
    refs/backup/<branch>); the base, branch_keep and allow-glob names stay on refs/heads and are compared there, and
    their backups are never leftovers. Also under v55 a non-lab team's integration and landing branches are allowed,
    here and on GitHub (refs/heads and refs/backup alike), and a wo/* ref here, on GitHub's refs/heads or as a backup is
    allowed until its work order is finished by its retired record (<wo>.retired.json) or by its name in a published
    row's wos (land/v55-published.jsonl), unless a live record, a held mark or an unreadable landed or retired record
    says otherwise (v55_wo_finished), whatever git says of its ancestry and whether a worktree has it checked out.
    Likewise a req/<zone>/rwt-<request> ref (a request worktree's branch, here or on GitHub, where v55's push writes
    it only as a backup) is allowed until its request is named in the wos of a published row of its zone while it has no live record
    and no folder wo/<zone>/<request> (v55_req_finished); a retired record alone never finishes it.
    Backup behind lists the allowed branches whose GitHub copy differs only because it is an ancestor of the local tip
    (v55_mirror's behind): the next push catches them up, so they are not in the not-mirrored list. Without v55 it is
    always empty."""
    repo = str(t.repo)
    def lines(*a):
        r = host.subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True)
        return [l for l in r.stdout.splitlines() if l]
    keep = host.kept_branches(t, team)
    allow = ["pin/*", *t.m.get("branch_allow", [])]
    checked_out, local, remote = host.branch_refs(lines)
    if getattr(t, "root", None):
        # An open work order's tree that the landing tool has detached for a set's check is still its work in progress
        # (Orc-Tessera #4346, D482).
        if str(host.TOOL_DIR / "share") not in host.sys.path:     # once: the loop calls this on every patrol
            host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
        from codeteam_detached_wo_branches import detached_wo_branches
        checked_out |= detached_wo_branches(host.Path(t.root) / "land" / "wo", lines("worktree", "list", "--porcelain"))

    v55 = host.land_v55(t)
    finished = host.v55_wo_finished(t) if v55 else None
    req_finished = host.v55_req_finished(t) if v55 else None
    team_branches = {t.integration, host.landing_branch(t)} if v55 and not t.lab else set()

    def ok(b):
        if finished and b.startswith("wo/"):
            return not finished(b)
        if req_finished and b.startswith("req/"):
            return not req_finished(b)
        return (b in keep or b in checked_out or b in team_branches
                or any(host.fnmatch.fnmatch(b, g) for g in allow))
    extra_local = host.local_leftovers(t, local, ok)
    # The mirror rule follows the manifest's flag alone; v5.5's backup copies branches to refs/backup/<branch> (S-23).
    if v55:
        mirror, extra_remote, behind = host.v55_mirror(t, remote, local, allow, lines)
        extra_remote = [r for r in extra_remote if not ((b := r.removeprefix("refs/backup/")) in team_branches
                                                        or (b.startswith(("wo/", "req/")) and ok(b)))]
    else:
        mirror = remote.get
        extra_remote = sorted(b for b in remote if not ok(b))
        behind = lambda b, sha: False
    differs = sorted(b for b in local if ok(b) and b not in checked_out - keep and mirror(b) != local[b])
    backup_behind = [b for b in differs if behind(b, local[b])]
    unmirrored = [b for b in differs if b not in backup_behind]
    return (extra_local, extra_remote, unmirrored, len(local), len(remote), sum(1 for b in local if ok(b)),
            backup_behind)
