from __future__ import annotations

host: object

_SWEEP_DUE_MIN = 60


def branch_leftovers(t, team):
    """Return local and remote leftovers, unmirrored branches, local, remote and allowed
    counts, backups behind and sweeps due. A failed git read raises RuntimeError except
    for merge-base, where failure means ancestry could not be established.

    Under [land] v55, non-lab integration and landing branches are allowed. Work orders
    and requests are allowed until v55_wo_finished or v55_req_finished says otherwise,
    even when checked out. Finished request backups are never remote leftovers; recent
    ones appear in sweep due. Differing zone backups and other ancestral backups count
    as behind. Neither main nor candidate is reported as unmirrored under v55.
    Without v55, backups behind and sweeps due are empty.
    """
    def lines(*args):
        result = host.subprocess.run(["git", "-C", str(t.repo), *args], capture_output=True, text=True)
        if result.returncode:
            if args[0] == "merge-base":
                return []
            raise RuntimeError(f"git {' '.join(args)}: {host.git_error_line(result)}")
        return [line for line in result.stdout.splitlines() if line]

    keep = host.kept_branches(t, team)
    allow = ["pin/*", *t.m.get("branch_allow", [])]
    checked_out, local, remote = host.branch_refs(lines)
    if getattr(t, "root", None):
        if str(host.TOOL_DIR / "share") not in host.sys.path:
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
    allowed = {b for b in local if ok(b)}
    compare = allowed - (checked_out - keep)
    if v55:
        mirror, candidates, behind = host.v55_mirror(t, remote, local, allow, lines)
        extra_remote, sweep_due = _remote_leftovers(t, candidates, team_branches, ok)
        unmirrored, backup_behind = _mirror_status(local, compare, mirror, behind)
    else:
        extra_remote = sorted(b for b in remote if not ok(b))
        unmirrored = sorted(b for b in compare if remote.get(b) != local[b])
        backup_behind, sweep_due = [], []
    return (extra_local, extra_remote, unmirrored, len(local), len(remote), len(allowed),
            backup_behind, sweep_due)


def _mirror_status(local, compare, mirror, behind):
    unmirrored, backup_behind = [], []
    for branch in sorted(compare):
        if mirror(branch) == local[branch]:
            continue
        if behind(branch, local[branch]):
            backup_behind.append(branch)
        elif branch not in {"main", "candidate"}:
            unmirrored.append(branch)
    return unmirrored, backup_behind


def _remote_leftovers(t, candidates, team_branches, ok):
    extra, finished_backups = [], []
    for ref in candidates:
        branch = ref.removeprefix("refs/backup/")
        if branch in team_branches or (branch.startswith(("wo/", "req/")) and ok(branch)):
            continue
        if ref.startswith("refs/backup/req/"):
            finished_backups.append(ref)
        else:
            extra.append(ref)
    return extra, _sweep_due(t, finished_backups)


def _sweep_due(t, finished_backups):
    """List finished request backups first published 0 to under _SWEEP_DUE_MIN minutes
    ago, in sorted order. Read each zone's publication times once."""
    now = host.datetime.now().astimezone()
    times = {}
    due = []
    for r in finished_backups:
        zone, _, last = r.removeprefix("refs/backup/req/").rpartition("/")
        if zone not in times:
            times[zone] = host.published_times(t, zone)
        when = times[zone].get(last.removeprefix("rwt-"))
        if when is not None and 0 <= (now - when).total_seconds() < _SWEEP_DUE_MIN * 60:
            due.append(r)
    return sorted(due)
