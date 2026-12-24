from __future__ import annotations

import sys

from dan.ports.session import Session
from dan.runtime.doors.checks import (
    check_feature,
    lane_worktree,
    refuse_if_landing,
    require_clean,
    unit_worktree,
)
from dan.runtime.git import git, head_branch, out
from dan.runtime.records import Records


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
