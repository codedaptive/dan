from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

# The v2 loop's hourly backup runs sweep-branches right after its push (v2/codeteam2/scheduler/runtime_backup.py,
# PUSH_THEN_SWEEP), so a published request's backup is deleted within the hour. Not the loop's backup_min: that can be
# 0 while the sweep still runs hourly.
_SWEEP_DUE_MIN = 60


def branch_leftovers(t, team):
    """(here not allowed, GitHub not allowed, allowed but not mirrored, the three counts, backup behind, sweep due) for
    branch-audit and patrol. Under [land] v55 the remote mirrors codeteam's own branches as refs/backup/<branch>,
    so their refs/heads copies are leftovers, and so is a backup whose branch is gone here (listed as
    refs/backup/<branch>); the base, branch_keep and allow-glob names stay on refs/heads and are compared there, and
    their backups are never leftovers. Also under v55 a non-lab team's integration and landing branches are allowed,
    here and on GitHub (refs/heads and refs/backup alike), and a wo/* ref here, on GitHub's refs/heads or as a backup is
    allowed until its work order is finished by its retired record (<wo>.retired.json; not one given up: no "joined"
    key, removed_by abandoned or folder-remove) or by its name in a published row's wos (land/v55-published.jsonl),
    unless a live record, a held mark or an unreadable landed or retired record says otherwise (v55_wo_finished),
    whatever git says of its ancestry and whether a worktree has it checked out.
    Likewise a req/<zone>/rwt-<request> ref (a request worktree's branch, here or on GitHub, where v55's push writes
    it only as a backup) is allowed until its request is named in the wos of a published row of its zone while it has no live record
    and no folder wo/<zone>/<request> (v55_req_finished); a retired record alone never finishes it.
    Backup behind lists the allowed branches whose GitHub copy differs only because it is an ancestor of the local tip
    (v55_mirror's behind): the next push catches them up, so they are not in the not-mirrored list. Sweep due lists,
    sorted, the GitHub-not-allowed refs/backup/req/<zone>/rwt-<request> backups whose request was first published
    (published_times of its zone) from 0 to under _SWEEP_DUE_MIN minutes ago: the loop's next sweep deletes them, so
    they leave the GitHub-not-allowed list. One with no publish time, a time that is naive or not an ISO time, one in
    the future, or one an hour or more old stays not allowed. Without v55 both lists are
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
        # (Orc-Tessera #4346).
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
    # The mirror rule follows the manifest's flag alone; v5.5's backup copies branches to refs/backup/<branch>.
    sweep_due = []
    if v55:
        mirror, extra_remote, behind = host.v55_mirror(t, remote, local, allow, lines)
        extra_remote = [r for r in extra_remote if not ((b := r.removeprefix("refs/backup/")) in team_branches
                                                        or (b.startswith(("wo/", "req/")) and ok(b)))]
        sweep_due = _sweep_due(t, extra_remote)
        extra_remote = [r for r in extra_remote if r not in sweep_due]
    else:
        mirror = remote.get
        extra_remote = sorted(b for b in remote if not ok(b))
        behind = lambda b, sha: False
    differs = sorted(b for b in local if ok(b) and b not in checked_out - keep and mirror(b) != local[b])
    backup_behind = [b for b in differs if behind(b, local[b])]
    unmirrored = [b for b in differs if b not in backup_behind]
    return (extra_local, extra_remote, unmirrored, len(local), len(remote), sum(1 for b in local if ok(b)),
            backup_behind, sweep_due)


def _sweep_due(t, extra_remote):
    """The refs/backup/req/<zone>/rwt-<request> entries of extra_remote (finished requests: ok kept the others out)
    whose request was published 0 to under _SWEEP_DUE_MIN minutes ago, sorted; each zone's times are read once."""
    now = host.datetime.now().astimezone()
    times = {}
    due = []
    for r in extra_remote:
        if not r.startswith("refs/backup/req/"):
            continue
        zone, _, last = r.removeprefix("refs/backup/req/").rpartition("/")
        if zone not in times:
            times[zone] = host.published_times(t, zone)
        when = times[zone].get(last.removeprefix("rwt-"))
        if when is not None and 0 <= (now - when).total_seconds() < _SWEEP_DUE_MIN * 60:
            due.append(r)
    return sorted(due)
