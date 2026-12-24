from __future__ import annotations

from dan.ports.session import Session
from dan.runtime.doors.checks import (
    check_feature,
    lane_worktree,
    refuse_if_landing,
    require_record,
)
from dan.runtime.doors.push_checks import push_checks
from dan.runtime.doors.push_lane import PushLane
from dan.runtime.doors.push_post import push_post
from dan.runtime.doors.push_record import push_record
from dan.runtime.doors.push_squash import push_squash
from dan.runtime.doors.squash import squash_onto
from dan.runtime.doors.warm_exchange import warm_exchange
from dan.runtime.lanes import Lanes
from dan.runtime.records import Records
from dan.runtime.worktrees import Worktrees


def cmd_push_up(session: Session, t, args) -> None:
    ports = session.ports
    refuse_if_landing(t, "push-up")
    team = Records.load_team(session, t, write=True)
    f = check_feature(args.feature)
    wt = lane_worktree(session, t, team, args.lane)
    push = PushLane(wt, t.target, args.lane, f)
    record = ((lambda: require_record(ports, t, wt, args.lane))
              if t.m.get("push_needs_record") and not args.untested else None)
    push_checks(ports, push, team, t.team_file, t.manifest, t.orc_name(), t.lab, record)
    new = push_squash(ports, push, args.message, args.untested,
                      lambda msg: squash_onto(ports, t, wt, t.target, msg), t.cmd("pull-down"))
    Worktrees.backup(session, t, t.prefix + args.lane, t.target)
    versions = {"python3": Lanes.tool_version(session, "python3"), "git": Lanes.tool_version(session, "git")}
    push_record(team, f, args.lane, new, versions, t.base if t.lab else None)
    Records.save_json(session, t.team_file, team)
    push_post(session, t, team, args.lane, f, t.target, new[:10], args.message,
              lambda: warm_exchange(session, t, args.lane))
