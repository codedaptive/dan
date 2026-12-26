from __future__ import annotations

from dan.ports.session import Session

from dan.runtime.lanes import Lanes
from dan.runtime.output import Output
from dan.runtime.records import Records

import collections
import json
import re
from pathlib import Path

from dan.manifest.landing import landing
from dan.runtime.api_resume.activity import (
    _last_activity,
    _someone_inside,
    _unit_open,
    _worktrees,
)
from dan.runtime.api_resume.removal import _has_own_change, _landed, _remove_wt
from dan.runtime.api_resume.requests import (
    drop_approved_request_branches,
    sweep_closed_requests,
)
from dan.runtime.api_resume.settings import BUILD_IDLE_HOURS


def retire_approved(session: Session, t, team, dry_run, only_lane="") -> int:
    """What `codeteam retire` does, for every approved feature, so no lane has to:
    approval is Orc-Moot's ruling that the work is done (DS5). Removes the unit
    worktree and branch (and its origin copy), once per feature. A worktree with
    uncommitted files, or a process inside, is left and reported."""
    ports = session.ports
    n = 0; changed = False
    for f, rec in team.get("features", {}).items():
        if not rec.get("approved") or rec.get("retired"):
            continue
        done = True
        for lane in rec.get("lanes", []):
            if only_lane and lane != only_lane:
                done = False; continue
            wt, b = t.unit_wt(lane, f), t.unit_branch(lane, f)
            has_b = ports.proc.run(['git', '-C', str(t.repo), 'rev-parse', '-q', '--verify', f'refs/heads/{b}'], stdin=None).returncode == 0
            if not ports.files.exists(wt) and not has_b:
                continue
            if ports.files.exists(wt) and _someone_inside(ports, wt):
                Output.say_line(session, f"  {lane}: {wt.name} left, a process is inside"); done = False; continue
            if dry_run:
                Output.say_line(session, f"  would retire {lane} {f}"); n += 1; continue
            if ports.files.exists(wt):
                r = ports.proc.capture(['git', '-C', str(t.repo), 'worktree', 'remove', str(wt)])
                if r.returncode:
                    Output.say_line(session, f"  {lane}: {wt.name} left: {r.stderr.strip()[:100]}"); done = False; continue
            ports.proc.run(['git', '-C', str(t.repo), 'branch', '-D', b], stdin=None)
            if t.origin_cleanup and has_b:
                ports.proc.run(['git', '-C', str(t.repo), 'push', '-q', 'origin', '--delete', b], stdin=None)
            team["created_worktrees"] = [w for w in team.get("created_worktrees", [])
                                         if (w["path"] if isinstance(w, dict) else w) != str(wt)]
            Output.say_line(session, f"  retired {lane} {f}"); n += 1
        if done and not dry_run:
            rec["retired"] = True; changed = True
    if changed:
        with_lock = Records.load_team(session, t, write=True)
        for f, rec in team.get("features", {}).items():
            if rec.get("retired") and f in with_lock.get("features", {}):
                with_lock["features"][f]["retired"] = True
        with_lock["created_worktrees"] = team.get("created_worktrees", with_lock.get("created_worktrees", []))
        Records.save_json(session, t.team_file, with_lock)
        # Give the team lock back now: the sweep that called this runs for minutes to hours
        # after it, and holding the lock blocked every promote and push-up meanwhile
        # (2026-10-23 05:30-07:30, set G's promote waited behind a sweep-accepted).
        Records.release_team_lock(session)
    return n


def sweep_landed_worktrees(session: Session, t, team, dry_run: bool, only_lane: str = ""):
    """The design: standing worktrees stay; every other worktree goes once its work is
    accepted on exchange; work not yet accepted stays. Accepted is judged by content (the
    worktree's own diff reverse-applies onto exchange, integration or base), because a
    squash leaves neither ancestry nor, always, a trailer. Removed only when clean
    (untracked included), unlocked and nobody inside; branches are kept. A gauntlet's two
    sides go together once either side is accepted. only_lane: just that lane's worktrees."""
    ports = session.ports
    repo = str(t.repo)
    standing = {str(ports.files.resolve(Lanes.lane_wt(session, t, n, r))): n for n, r in team["lanes"].items()}
    lane_dirs = {str(ports.files.resolve(t.lane_dir(n))): n for n in team["lanes"]}
    lane_paths = sorted(((r.get("path") or "").rstrip("/"), n) for n, r in team["lanes"].items() if r.get("path") not in (None, "", "."))
    tiers = [(x, x) for x in (t.exchange, t.integration, t.base) if x and
             ports.proc.run(['git', '-C', repo, 'rev-parse', '-q', '--verify', x], stdin=None).returncode == 0]
    trees = [tr for tr in _worktrees(ports, t.repo) if not tr.get("bare")]
    def lane_of(rp, head):
        lane = next((n for d, n in lane_dirs.items() if rp.startswith(d + "/")), None)
        if lane:
            return lane
        files = ports.proc.capture(['git', '-C', repo, 'diff', '--name-only', f'{head}~1', head]).stdout.split()
        hits = collections.Counter(n for f in files for lp, n in lane_paths if lp and f.startswith(lp + "/"))
        return hits.most_common(1)[0][0] if hits else None
    def lane_head(n):
        return ports.proc.capture(['git', '-C', str(Lanes.lane_wt(session, t, n, team['lanes'][n])), 'rev-parse', 'HEAD']).stdout.strip()
    land_trees = set()
    if landing(t):              # v5: a registered work order tree goes when it lands (codeteam-land), not here
        for f in ports.files.glob(t.root / 'land' / 'wo', '*.json'):
            try:
                land_trees.add(str(ports.files.resolve(Path(json.loads(ports.files.read_text(f))['tree']))))
            except (OSError, ValueError, KeyError):
                pass
    def removable(tr):
        path = Path(tr.get("worktree", "")); rp = str(ports.files.resolve(path)) if ports.files.is_dir(path) else ""
        if not rp or rp in standing or rp in land_trees or tr.get("locked"):
            return None
        branch = str(tr.get("branch", "")).removeprefix("refs/heads/")
        if branch.startswith(("snap/", "pin/", "lane/")):
            return None
        if _unit_open(team, branch):
            return None
        if not (rp.startswith(tuple(d + "/" for d in lane_dirs)) or "/.claude/worktrees/" in rp):
            return None
        if ports.proc.capture(['git', '-C', rp, 'status', '--porcelain']).stdout.strip():
            return None
        if _someone_inside(ports, path):
            return None
        return path, rp, branch, tr.get("HEAD", "")
    removed = retire_approved(session, t, team, dry_run, only_lane)
    cands = [c for c in map(removable, trees) if c]
    gauntlet = collections.defaultdict(list)
    for path, rp, branch, head in cands:
        m = re.match(r"stream/(.+)/[ab]$", branch)
        if m:
            gauntlet[m[1]].append((path, rp, branch, head))
            continue
        if only_lane and lane_of(rp, head) != only_lane:
            continue
        where = _landed(ports, repo, head, tiers)
        # A worktree with no commit of its own looks landed; when it is new, it is a lead
        # that has not started. "Its own" is measured against its lane's standing worktree:
        # cut from a lane head whose squashed work is already on exchange, its diff from
        # exchange is the lane's, not its own (CW3, SynapseKit 2026-10-22 18:57).
        # Such a worktree goes only once idle BUILD_IDLE_HOURS.
        lane = lane_of(rp, head)
        lh = lane_head(lane) if lane else ""
        beyond_lane = not (lh and ports.proc.run(['git', '-C', repo, 'merge-base', '--is-ancestor', head, lh], capture="inherit", stdin=None).returncode == 0)
        no_own = not beyond_lane or not _has_own_change(ports, repo, head, tiers)
        if where and no_own and _last_activity(ports, path) > ports.clock.now() - BUILD_IDLE_HOURS * 3600:
            continue
        if where:
            removed += _remove_wt(session, t, rp, f"accepted on {where}", dry_run)
    for slug, sides in gauntlet.items():
        if only_lane and not any(lane_of(sd[1], sd[3]) == only_lane for sd in sides):
            continue
        if any(_landed(ports, repo, side[3], tiers) for side in sides):
            for s in sides:
                removed += _remove_wt(session, t, s[1], f"gauntlet {slug} decided", dry_run, drop_branch=True, branch=s[2])
    removed += sweep_closed_requests(session, t, team, dry_run, only_lane, tiers)
    removed += drop_approved_request_branches(session, t, team, dry_run, only_lane)
    Output.say_line(session, f"accepted-worktree sweep{' ' + only_lane if only_lane else ''}: {'would remove' if dry_run else 'removed'} {removed}")
