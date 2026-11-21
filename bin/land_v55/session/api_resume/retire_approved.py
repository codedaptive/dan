from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def retire_approved(t, team, dry_run, only_lane="") -> int:
    """What `codeteam retire` does, for every approved feature, so no lane has to:
    approval is Orc-Moot's ruling that the work is done (DS5). Removes the unit
    worktree and branch (and its origin backup), once per feature. A worktree with
    uncommitted files, or a process inside, is left and reported."""
    n = 0; changed = False
    for f, rec in team.get("features", {}).items():
        if not rec.get("approved") or rec.get("retired"):
            continue
        done = True
        for lane in rec.get("lanes", []):
            if only_lane and lane != only_lane:
                done = False; continue
            wt, b = t.unit_wt(lane, f), t.unit_branch(lane, f)
            has_b = host.subprocess.run(["git", "-C", str(t.repo), "rev-parse", "-q", "--verify", f"refs/heads/{b}"],
                                   capture_output=True).returncode == 0
            if not wt.exists() and not has_b:
                continue
            if wt.exists() and host._someone_inside(wt):
                host.say_line(f"  {lane}: {wt.name} left, a process is inside"); done = False; continue
            if dry_run:
                host.say_line(f"  would retire {lane} {f}"); n += 1; continue
            if wt.exists():
                r = host.subprocess.run(["git", "-C", str(t.repo), "worktree", "remove", str(wt)], capture_output=True, text=True)
                if r.returncode:
                    host.say_line(f"  {lane}: {wt.name} left: {r.stderr.strip()[:100]}"); done = False; continue
            host.subprocess.run(["git", "-C", str(t.repo), "branch", "-D", b], capture_output=True)
            if t.backup and has_b:
                host.subprocess.run(["git", "-C", str(t.repo), "push", "-q", "origin", "--delete", b], capture_output=True)
            team["created_worktrees"] = [w for w in team.get("created_worktrees", [])
                                         if (w["path"] if isinstance(w, dict) else w) != str(wt)]
            host.say_line(f"  retired {lane} {f}"); n += 1
        if done and not dry_run:
            rec["retired"] = True; changed = True
    if changed:
        with_lock = host.load_team(t, write=True)
        for f, rec in team.get("features", {}).items():
            if rec.get("retired") and f in with_lock.get("features", {}):
                with_lock["features"][f]["retired"] = True
        with_lock["created_worktrees"] = team.get("created_worktrees", with_lock.get("created_worktrees", []))
        host.save_json(t.team_file, with_lock)
        # Give the team lock back now: the sweep that called this runs for minutes to hours
        # after it, and holding the lock blocked every promote and push-up meanwhile
        # (2026-10-23 05:30-07:30, set G's promote waited behind a sweep-accepted).
        host.release_team_lock()
    return n
