from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

from dan.ports.session import Session
from dan.runtime.doors.checks import (
    check_feature,
    lane_worktree,
    refuse_if_landing,
    require_clean,
    require_record,
    unit_worktree,
)
from dan.runtime.doors.push_checks import push_checks
from dan.runtime.doors.push_post import push_post
from dan.runtime.doors.push_record import push_record
from dan.runtime.doors.push_squash import push_squash
from dan.runtime.doors.squash import squash_onto
from dan.runtime.git import git, head_branch, out
from dan.runtime.lanes import Lanes
from dan.runtime.output import Output
from dan.runtime.records import Records
from dan.runtime.worktrees import Worktrees


def cmd_push_up(session: Session, t, args) -> None:
    ports = session.ports
    refuse_if_landing(t, "push-up")
    team = Records.load_team(session, t, write=True)
    f = check_feature(args.feature)
    wt = lane_worktree(session, t, team, args.lane)
    record = ((lambda: require_record(ports, t, wt, args.lane))
              if t.m.get("push_needs_record") and not args.untested else None)
    push_checks(ports, wt, t.target, args.lane, f, team, t.team_file, t.manifest, t.orc_name(), t.lab, record)
    new = push_squash(ports, wt, t.target, args.lane, f, args.message, args.untested,
                      lambda msg: squash_onto(ports, t, wt, t.target, msg), t.cmd("pull-down"))
    Worktrees.backup(session, t, t.prefix + args.lane, t.target)
    versions = {"python3": Lanes.tool_version(session, "python3"), "git": Lanes.tool_version(session, "git")}
    push_record(team, f, args.lane, new, versions, t.base if t.lab else None)
    Records.save_json(session, t.team_file, team)
    push_post(session, t, team, args.lane, f, t.target, new[:10], args.message,
              lambda: warm_exchange(session, t, args.lane))


def warm_exchange(session: Session, t, lane):
    """After a zone's work lands on exchange, build that zone there in the background
    (BUILD-REBUILD 2.3, 2026-10-23): `make warm-build` compiles its tests through the caches
    in the exchange worktree, so the Swift compile cache holds the newest exchange code and
    exchange's cargo-target (the folder new worktrees copy) is current before any zone needs
    them. Mechanical, no agent; output in <team>/warm-exchange.log. Never blocks the push."""
    ports = session.ports
    team = Records.load_team(session, t)
    zone = team["lanes"].get(lane, {}).get("path", "")
    if not zone or zone == "." or str(t.env.get("MOOT_SWIFT_XCODE", "")) != "1":
        return
    ex = t.ex_wt()
    if not ports.files.is_dir(Path(ex)):
        return
    env = dict(ports.env, **{k: t.expand(v) for k, v in t.env.items()}, CODETEAM_ZONE=zone,
               MAKEFILES=str(ports.checkout / "zone" / "zone.mk"), CODETEAM_HOME=str(ports.checkout))
    log = t.home / "warm-exchange.log"
    ports.files.append(log, f"\n== {datetime.fromtimestamp(ports.clock.now()).strftime('%Y-%m-%d %H:%M:%S')} {lane} ({zone})\n")
    ports.proc.spawn_detached(["nice", "-n", "10", "make", "--no-print-directory", "warm-build"], cwd=ex, env=env,
                     log=str(log))
    Output.say_line(session, f"{lane}: warming exchange ({zone}) in the background")


def cmd_pull_down(session: Session, t, args):
    """exchange (lab: base) -> lane; or, with -f, lane -> worker."""
    ports = session.ports
    refuse_if_landing(t, "pull-down")
    team = Records.load_team(session, t)
    if args.feature:
        wt = unit_worktree(session, t, team, args.lane, check_feature(args.feature))
        src = t.prefix + args.lane
    else:
        wt = lane_worktree(session, t, team, args.lane)
        src = t.target
    require_clean(ports, wt)
    r = git(ports, wt, "merge", "--no-edit", "-q", src, check=False)
    if r.returncode:
        files = out(ports, wt, "diff", "--name-only", "--diff-filter=U")
        sys.exit(f"merge of {src} has conflicts in:\n{files}\n"
                 "Resolve them and commit, or run `git merge --abort`.")
    print(f"{head_branch(ports, wt)} is up to date with {src}", file=session.ports.stdout())
