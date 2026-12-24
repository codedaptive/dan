from __future__ import annotations

from dan.ports.session import Session

from dan.runtime.lanes import Lanes
from dan.runtime.output import Output
from dan.runtime.records import Records
from dan.manifest.seat_display import seat_display

from dan.runtime.git import (
    _git_env,
    is_dirty,
)


def cmd_link_guides(session: Session, t, args):
    """In each lane whose guide is AGENTS.md and has no CLAUDE.md, add
    CLAUDE.md -> AGENTS.md and commit it on the lane branch under the lane's
    name. Lanes in auto mode are refused this step as self-modification."""
    ports = session.ports
    team = Records.load_team(session, t)
    for n, r in team["lanes"].items():
        if r.get("ref") or not r["guide"].endswith("AGENTS.md"):
            continue
        wt = Lanes.lane_wt(session, t, n, r)
        guide = wt / r["guide"]
        link_path = guide.with_name("CLAUDE.md")
        if not ports.files.exists(guide):
            Output.say_line(session, f"{n}: no guide yet")
            continue
        if ports.files.exists(link_path) or ports.files.is_link(link_path):
            Output.say_line(session, f"{n}: CLAUDE.md already present")
            continue
        if is_dirty(ports, wt):
            Output.say_line(session, f"{n}: worktree has uncommitted changes; skipped")
            continue
        ports.files.symlink(link_path, 'AGENTS.md')
        coord = seat_display(t.m, n, team["lanes"])
        env = dict(_git_env(ports), GIT_AUTHOR_NAME=coord, GIT_COMMITTER_NAME=coord)
        rel = str(link_path.relative_to(wt))
        ports.proc.checked(['git', '-C', str(wt), 'add', rel], env=env)
        ports.proc.checked(['git', '-C', str(wt), 'commit', '-q', '-m', f'docs({n}): CLAUDE.md links to the lane guide'], env=env)
        Output.say_line(session, f"{n}: CLAUDE.md linked and committed")
