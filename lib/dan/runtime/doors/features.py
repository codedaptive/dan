from __future__ import annotations

from dan.ports.session import Session

from dan.runtime.provision import Provision
from dan.runtime.records import Records
from dan.runtime.worktrees import Worktrees

import sys

from dan.runtime.doors.accept import start_sweep
from dan.runtime.doors.checks import (
    check_feature,
    feature_rec,
    lane_worktree,
    require_clean,
    unit_worktree,
)
from dan.runtime.doors.squash import (
    carried_trailers,
    originals,
    squash_message,
    squash_onto,
)
from dan.runtime.git import git


# ---- workers
def cmd_unit(session: Session, t, args):
    """A worker worktree for one feature, cut from the lane branch."""
    team = Records.load_team(session, t, write=True)
    f = check_feature(args.feature)
    lane_worktree(session, t, team, args.lane)
    wt = t.unit_wt(args.lane, f)
    # Only the new path goes to stdout. Keep setup diagnostics local to this session.
    stdout = session.ports.stdout
    session.ports.stdout = session.ports.stderr
    try:
        Worktrees.ensure_worktree(session, t, team, wt, branch=t.unit_branch(args.lane, f), start=t.prefix + args.lane)
        Provision.provision_claude(session, t, wt, t.ledger(args.lane) / "memory")
    finally:
        session.ports.stdout = stdout
    rec = feature_rec(team, f)
    if args.lane not in rec["lanes"]:
        rec["lanes"].append(args.lane)
    Records.save_json(session, t.team_file, team)
    print(wt, file=session.ports.stdout())


def cmd_squash(session: Session, t, args):
    """Squash a worker's feature into one commit on its lane."""
    ports = session.ports
    team = Records.load_team(session, t)
    f = check_feature(args.feature)
    uw = unit_worktree(session, t, team, args.lane, f)
    lw = lane_worktree(session, t, team, args.lane)
    require_clean(ports, uw)
    lb, ub = t.prefix + args.lane, t.unit_branch(args.lane, f)
    body = originals(ports, uw, f"{lb}..HEAD")
    new = squash_onto(ports, t, uw, lb, squash_message(args.message, body, [f"Feature: {f}", f"Lane: {args.lane}",
                                                                   *carried_trailers(ports, uw, f"{lb}..HEAD")]))
    if new is None:
        sys.exit(f"{lb} has moved since this worker last pulled. Run:\n  "
                 f"{t.cmd('pull-down')} {args.lane} -f {f}")
    git(ports, uw, "merge", "--no-edit", "-q", lb)       # same files: keeps the worker in step
    Worktrees.backup(session, t, lb, ub)
    print(f"squashed {f} into {lb} as {new[:10]} ({lw.name})", file=session.ports.stdout())


def cmd_backup(session: Session, t, args):
    team = Records.load_team(session, t)
    lane_worktree(session, t, team, args.lane)
    branches = [t.unit_branch(args.lane, args.feature)] if args.feature else [t.prefix + args.lane]
    if not t.backup:
        sys.exit("this team keeps its branches local")
    Worktrees.backup(session, t, *branches)
    print(f"backed up {', '.join(branches)}", file=session.ports.stdout())


def cmd_retire(session: Session, t, args):
    ports = session.ports
    team = Records.load_team(session, t, write=True)
    f = check_feature(args.feature)
    rec = team.get("features", {}).get(f)
    if not rec or not rec.get("approved"):
        sys.exit(f"feature '{f}' is not approved; its worktrees stay")
    wt, b = t.unit_wt(args.lane, f), t.unit_branch(args.lane, f)
    if ports.files.exists(wt):
        r = git(ports, t.repo, "worktree", "remove", wt, check=False)
        if r.returncode:
            sys.exit(f"{wt} was left in place: {r.stderr.strip()}")
    git(ports, t.repo, "branch", "-D", b, check=False)
    if t.backup and git(ports, t.repo, "remote", "get-url", "origin", check=False).returncode == 0:
        git(ports, t.repo, "push", "-q", "origin", "--delete", b, check=False)
    team["created_worktrees"] = [w for w in team.get("created_worktrees", [])
                                 if (w["path"] if isinstance(w, dict) else w) != str(wt)]
    Records.save_json(session, t.team_file, team)
    print(f"retired {wt.name}", file=session.ports.stdout())


# ---- approval and retirement
def cmd_approve(session: Session, t, args):
    ports = session.ports
    team = Records.load_team(session, t, write=True)
    f = check_feature(args.feature)
    rec = team.get("features", {}).get(f)
    if not rec:
        sys.exit(f"unknown feature '{f}'")
    if not t.lab and rec["state"] == "lanes":
        sys.exit(f"feature '{f}' is not on {t.integration} yet")
    rec["approved"] = True
    Records.save_json(session, t.team_file, team)
    # The sweep retires approved features' worktrees itself; start it now (DS5).
    start_sweep(ports, t)
    print(f"feature {f} approved; its worktrees are being retired", file=session.ports.stdout())
