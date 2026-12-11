from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_sweep(t: Team, args):
    """Cron, hourly. Remove request worktrees whose squash (Worktree: trailer)
    is in a standing worktree, and unnamed ones that hold no work. A worktree
    an open ledger row names stays until its squash lands. Each one left is
    posted once, to the lane whose ledger names it, or to the orchestrator."""
    team = host.load_team(t)
    gitc = lambda cwd, *a: host.subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True)
    lanes = {n: str(host.lane_wt(t, n, r)) for n, r in team["lanes"].items() if not r.get("ref")}
    ledgers = {}
    for n in lanes:
        f = host.lane_ledger_dir(t, n, team["lanes"][n]) / ".ledger.md"
        ledgers[n] = f.read_text() if f.exists() else ""
    trees, cur = [], {}
    for line in gitc(str(t.repo), "worktree", "list", "--porcelain").stdout.splitlines() + [""]:
        if not line:
            if cur:
                trees.append(cur)
            cur = {}
        else:
            k, _, v = line.partition(" ")
            cur[k] = v

    landed_ids = {}
    for n, swt in lanes.items():
        log = gitc(swt, "log", "HEAD", "--since=60.days", "--format=%(trailers:key=Worktree,valueonly)").stdout
        for w in log.split():
            landed_ids.setdefault(w, n)

    def in_swt(swt, wid, branch):
        if wid in landed_ids:
            return True
        return bool(branch) and gitc(swt, "merge-base", "--is-ancestor", branch, "HEAD").returncode == 0

    left = {}
    for tr in trees:
        path = tr.get("worktree", "")
        if "/.claude/worktrees/" not in path:
            continue
        wid = host.Path(path).name
        branch = tr.get("branch", "").removeprefix("refs/heads/")
        short_id = wid.removeprefix("agent-")
        owners = [n for n, text in ledgers.items() if short_id in text]
        homes = owners or list(lanes)
        if wid in landed_ids:
            landed = landed_ids[wid]
        elif owners:
            landed = None      # an open request in its zone's ledger stays until its squash lands
        else:
            landed = "no zone" if any(in_swt(lanes[n], wid, branch) for n in homes) else None
            # By ancestry alone a just-made worktree is "in" its SWT; it goes only once idle.
            if landed and host._last_activity(host.Path(path)) > host.time.time() - host.BUILD_IDLE_HOURS * 3600:
                landed = None
        clean = not gitc(path, "status", "--porcelain").stdout.strip()
        if landed and clean and args.dry_run:
            host.say_line(f"{landed}: would sweep {wid}")
            continue
        if landed and clean and gitc(str(t.repo), "worktree", "remove", path).returncode == 0:
            if branch:
                gitc(str(t.repo), "branch", "-D", branch)
            host.say_line(f"{landed}: swept {wid}")
            continue
        left.setdefault(owners[0] if len(owners) == 1 else "", []).append(wid)

    host.sweep_scratchpads(t, team, args.dry_run)
    host.sweep_land_tmp(t, args.dry_run)
    host.sweep_orphan_worktrees(t, team, args.dry_run)
    host.sweep_landed_worktrees(t, team, args.dry_run)
    host.sweep_builds_and_units(t, team, args.dry_run)
    if not host.branches_swept_by_loop(t):
        host.sweep_landed_branches(t, team, args.dry_run)
    if not args.dry_run:
        host.tm_exclude_team(t)
    if args.dry_run:
        for owner, wids in left.items():
            host.say_line(f"{owner or t.orc_name()}: would report {', '.join(wids)}")
        return
    mark = t.home / "sweep-reported.json"
    reported = host.load_json(mark, {})
    for owner, wids in left.items():
        new = [w for w in wids if w not in reported.get(owner, [])]
        if not new:
            continue
        if owner:
            host.post(t, t.lane_channel(owner), host.IDLE_SENDER, "NOTE", owner,
                 "Request worktrees not yet in the SWT: " + ", ".join(new))
        else:
            host.post(t, t.general, host.IDLE_SENDER, "NOTE", t.orc_name(),
                 "Request worktrees that no zone ledger names, and whose work is in no SWT: "
                 + ", ".join(new))
    host.save_json(mark, {o: sorted(w) for o, w in left.items()})
