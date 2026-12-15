from __future__ import annotations

from dan.runtime.idle import IDLE_SENDER
from dan.runtime.lanes import Lanes
from dan.runtime.output import Output
from dan.runtime.records import Records
from dan.runtime.say import Say

from pathlib import Path

from dan.ports.session import RuntimePorts, Session
from dan.runtime.api_resume.accepted import sweep_landed_worktrees
from dan.runtime.api_resume.activity import (
    _last_activity,
    _worktrees,
)
from dan.runtime.api_resume.branch_sweep import sweep_landed_branches
from dan.runtime.api_resume.builds import sweep_builds_and_units
from dan.runtime.api_resume.cleanup import (
    sweep_land_tmp,
    sweep_orphan_worktrees,
    sweep_scratchpads,
)
from dan.runtime.api_resume.settings import BUILD_IDLE_HOURS
from dan.runtime.exclusions import tm_exclude_team


def cmd_sweep(session: Session, t, args):
    """Cron, hourly. Remove request worktrees whose squash (Worktree: trailer)
    is in a standing worktree, and unnamed ones that hold no work. A worktree
    an open ledger row names stays until its squash lands. Each one left is
    posted once, to the lane whose ledger names it, or to the orchestrator."""
    ports = session.ports
    team = Records.load_team(session, t)
    gitc = lambda cwd, *a: ports.proc.capture(['git', '-C', cwd, *a])
    lanes = {n: str(Lanes.lane_wt(session, t, n, r)) for n, r in team["lanes"].items() if not r.get("ref")}
    ledgers = {}
    for n in lanes:
        f = Lanes.lane_ledger_dir(session, t, n, team["lanes"][n]) / ".ledger.md"
        ledgers[n] = ports.files.read_text(f) if ports.files.exists(f) else ""
    trees = _worktrees(ports, t.repo)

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
        wid = Path(path).name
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
            if landed and _last_activity(ports, Path(path)) > ports.clock.now() - BUILD_IDLE_HOURS * 3600:
                landed = None
        clean = not gitc(path, "status", "--porcelain").stdout.strip()
        if landed and clean and args.dry_run:
            Output.say_line(session, f"{landed}: would sweep {wid}")
            continue
        if landed and clean and gitc(str(t.repo), "worktree", "remove", path).returncode == 0:
            if branch:
                gitc(str(t.repo), "branch", "-D", branch)
            Output.say_line(session, f"{landed}: swept {wid}")
            continue
        left.setdefault(owners[0] if len(owners) == 1 else "", []).append(wid)

    sweep_scratchpads(session, t, team, args.dry_run)
    sweep_land_tmp(session, t, args.dry_run)
    sweep_orphan_worktrees(session, t, team, args.dry_run)
    sweep_landed_worktrees(session, t, team, args.dry_run)
    sweep_builds_and_units(session, t, team, args.dry_run)
    if not branches_swept_by_loop(ports, t):
        sweep_landed_branches(session, t, team, args.dry_run)
    if not args.dry_run:
        tm_exclude_team(ports, t)
    if args.dry_run:
        for owner, wids in left.items():
            Output.say_line(session, f"{owner or t.orc_name()}: would report {', '.join(wids)}")
        return
    mark = t.home / "sweep-reported.json"
    reported = Records.load_json(session, mark, {})
    for owner, wids in left.items():
        new = [w for w in wids if w not in reported.get(owner, [])]
        if not new:
            continue
        if owner:
            Say.post(session, t, t.lane_channel(owner), IDLE_SENDER, "NOTE", owner,
                 "Request worktrees not yet in the SWT: " + ", ".join(new))
        else:
            Say.post(session, t, t.general, IDLE_SENDER, "NOTE", t.orc_name(),
                 "Request worktrees that no zone ledger names, and whose work is in no SWT: "
                 + ", ".join(new))
    Records.save_json(session, mark, {o: sorted(w) for o, w in left.items()})


def branches_swept_by_loop(ports: RuntimePorts, t) -> bool:
    """A team on codeteam v2 has its branch sweep in its loop's hourly backup (`sweep-branches`, after the push, or
    alone when the loop pushes nothing: backup off, no origin), not in cron's `sweep`: git reaches GitHub from
    the loop, and from cron it has not since 2026-11-13 14:10 ("could not read Username for 'https://github.com':
    Device not configured", every team)."""
    return ports.files.exists(t.home / 'v2' / 'up')


def cmd_sweep_branches(session: Session, t, args):
    n = sweep_landed_branches(session, t, Records.load_team(session, t), args.dry_run)
    print(f"{n} landed branch{'es' if n != 1 else ''} {'would be ' if args.dry_run else ''}deleted", file=session.ports.stdout())
