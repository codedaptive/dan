from __future__ import annotations

import dan.landing.approval.storage as approval_storage
import dan.landing.approval.verify as approval_verify
import dan.landing.landing.integration as landing_integration
import dan.landing.landing.membership as landing_membership
import dan.landing.moves.locks as moves_locks
from dan.landing.approval.on_integration import on_integration
from dan.landing.approval.records import approval_record, fix_record
from dan.landing.approval.retention import kept_approval, save_kept_approval
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.records.notices import ready_to_builder
from dan.landing.shared.commands import GATE, die, git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_approve(ports: LandingPorts, team, a):
    """Record the approval of a zone's squash out at the commit its reviewer read (SPEC v5.5 §7.3-7.4). a.change (a
    change ID or a commit) is resolved once, to its change ID, which only the printed lines use, and its current
    commit, whose zone (zone_at_commit) the approval is saved under. With --with-fix REQUEST, run before the fold of
    Kong's fix request REQUEST into the squash: the approval sits at the reviewed commit and records the request's
    name, tip and diff from its start commit (_approve_with_fix). Without a commit, re-record the approval at the current commit when rerecord_approval keeps
    it; exit 3 when it changed, or when the current commit was made before the approval or their order cannot be shown.
    While the squash is on integration (on_integration), exit 5 on any path for an approval at another commit whose
    patch differs from the landed one's; one at another commit with the same patch is re-recorded from the landed
    commit (save_kept_approval), keeping the landed approval (SPEC v5.5 §7 step 1).
    Each save runs under the approvals lock (SPEC v5.5 §9); each approval saved tells the
    integration builder (ready_to_builder), with when it lands (landing_when, SPEC v5.5 §8)."""
    require_v55(ports, "approve", team)
    with jj_failures(ports, f"approve {a.change}"):
        change_id, current = ports.history.resolve_revision(team.repo, a.change)
        zone = landing_integration.zone_at_commit(ports, team, current, f"approve {a.change}")
        previous = approval_storage.approved_commit(ports, team, zone, current)
        landed = _landed_member(ports, team, a.change, change_id, current)
        if getattr(a, "with_fix", None):
            _approve_with_fix(ports, team, a, change_id, zone, current, previous)
            return
        if a.commit is None:
            rerecord_approval(ports, team, a.change, change_id, zone, current, previous)
            return
        if a.commit != current:
            die(ports, f"approve {a.change}: it is at {current}, not {a.commit}; review it again")
        with moves_locks.approvals_lock(ports, team):
            if landed and landed["commit"] != current:
                save_kept_approval(ports, team, zone, change_id, current, ("re-record", landed["commit"]), previous)
            else:
                approval_storage.save_approval(ports, team, zone, current, "review", previous)
        ports.emit(f"approved {change_id} {current}")
        ready_to_builder(team, zone, change_id, current, landing_membership.landing_when(ports, team, zone, current))


def _landed_member(ports: LandingPorts, team, change: str, change_id: str, current: str) -> dict | None:
    """The landed member of change_id while it is on integration (on_integration), or None; dies with exit 5 when
    current is another commit whose patch differs from the landed one's (SPEC v5.5 §7 step 1)."""
    found = on_integration(ports, team, change_id)
    if found is None:
        return None
    record, member = found
    if member["commit"] != current and not ports.workflow.unchanged_since(team.repo, current, member["commit"]):
        die(
            ports,
            f"approve {change}: {change_id} is on integration at {member['commit']} in the landing "
            f"{' '.join(m['change_id'] for m in landing_membership.landing_members(record))}"
            f"{' at ' + record['position'] if record.get('position') else ''}; approve it again after that landing "
            "publishes or the squash is backed out",
        )
    return member


def _approve_with_fix(ports: LandingPorts, team, a, change_id, zone, current, previous):
    """Approve the zone's squash at a.commit, its current commit, with Kong's fix request a.with_fix: its branch
    req/<zone>/<request> gives the tip, its merge-base with zone/<zone> the folder's start commit, and the fix is the
    text of fix_diff from start to tip. Record "review-fix" at a.commit with the fix part fix_record builds (reviewed
    a.commit, the fix, the request's name, the tip). Die, recording nothing, when a.commit is missing or not current,
    when the request's branch does not exist, when a.commit has no Wuji-Squash-Of trailer, when the zone commit that
    trailer names (the squash's source: ccwuji makes the squash from it, off zone/<zone>) is not the start or an
    ancestor of it, or when the fix changes nothing. Saved,
    the integration builder is told it lands once the fix request is folded (ready_to_builder)."""
    if a.commit is None:
        die(ports, f"approve {a.change}: --with-fix needs the reviewed COMMIT")
    if a.commit != current:
        die(ports, f"approve {a.change}: it is at {current}, not {a.commit}; review it again")
    request = a.with_fix
    branch = f"refs/heads/req/{zone}/{request}"
    tip = git(ports, team.repo, "rev-parse", "--verify", "--quiet", f"{branch}^{{commit}}", check=False).stdout.strip()
    if not tip:
        die(ports, f"approve {a.change}: no fix request {request} in zone {zone} ({branch} does not exist)")
    start = git(ports, team.repo, "merge-base", tip, f"refs/heads/zone/{zone}", check=False).stdout.strip()
    source = _squash_source(ports, team, a.commit)
    if not source:
        die(ports, f"approve {a.change}: {a.commit} has no Wuji-Squash-Of trailer, so its fix cannot be placed")
    if not start or git(ports, team.repo, "merge-base", "--is-ancestor", source, start, check=False).returncode:
        die(
            ports,
            f"approve {a.change}: fix request {request} starts at {start or 'no commit of zone/' + zone}, not "
            f"at or after {source}, the zone commit {a.commit} was made from; cut the fix folder from the zone",
        )
    fix = ports.history.fix_diff(team.repo, start, tip)
    if not fix.strip():
        die(
            ports,
            f"approve {a.change}: fix request {request} changes nothing since {a.commit}; "
            f"approve {a.change} {a.commit}",
        )
    record = fix_record({"reviewed": a.commit, "fix": fix, "fix_request": request, "fix_tip": tip})
    with moves_locks.approvals_lock(ports, team):
        approval_storage.save_approval(ports, team, zone, a.commit, "review-fix", previous, fix=record)
    ports.emit(
        f"approved {change_id} {a.commit} with the fix request {request}; land-change holds it until "
        f"fold {zone} --fix {request}"
    )
    ready_to_builder(team, zone, change_id, a.commit, f"it lands once the fix request {request} is folded in")


def _squash_source(ports: LandingPorts, team, commit):
    """The zone commit the squash commit was made from, its Wuji-Squash-Of trailer; "" when it has none."""
    return git(
        ports, team.repo, "log", "-1", "--format=%(trailers:key=Wuji-Squash-Of,valueonly,separator=)", commit
    ).stdout.strip()


def rerecord_approval(
    ports: LandingPorts, team: Team, change: str, change_id: str, zone: str, current: str, previous: str | None
) -> None:
    """Move the approval of the zone's squash out to its current commit when kept_approval keeps it: the diff unchanged
    since (settled S-3), or only Kong's recorded fix since the commit the approval names; exit 3 otherwise. The keep
    runs forward only: when current was made before the approval (made_after_approval False), or their order cannot
    be shown (None), it exits 3 before kept_approval is asked and saves nothing. The save runs under the approvals
    lock, after reading the approval at previous again there: one already moved to current since the first read (a
    zone move re-recorded it) prints unchanged and saves nothing; one a send-back dropped (it names neither previous
    nor current) is refused with exit 3 and nothing is saved (SPEC v5.5 §9). A move saved tells the integration
    builder (ready_to_builder) when it lands (landing_when); an approval already at current tells no one. change and change_id only name the
    squash in the printed lines and the builder's READY."""
    if previous is None:
        die(ports, f"approve {change}: no approval recorded; review it and approve {change} <commit>")
    if previous == current:
        ports.emit(f"approved {change_id} {current} (unchanged)")
        return
    verdict = approval_verify.made_after_approval(
        ports, team, approval_record(ports, team, zone, previous) or {}, current
    )
    if verdict is False:
        die(
            ports,
            f"approve {change}: {current} is older than its approval at {previous}; review it and approve "
            f"{change} {current}",
            GATE,
        )
    if verdict is None:
        die(
            ports,
            f"approve {change}: the order of {current} and its approval at {previous} cannot be shown (a time "
            f"is unreadable); review it and approve {change} {current}",
            GATE,
        )
    kept = kept_approval(ports, team, zone, previous, current)
    if kept is None:
        die(
            ports,
            f"approve {change}: changed since its approval at {previous}; review show --since-approval, then "
            f"approve {change} {current}",
            GATE,
        )
    with moves_locks.approvals_lock(ports, team):
        recorded = (approval_record(ports, team, zone, previous) or {}).get("commit_id")
        if recorded == current:
            ports.emit(f"approved {change_id} {current} (unchanged)")
            return
        if recorded != previous:
            die(ports, f"approve {change}: its approval at {previous} was dropped; Kong reviews it again", GATE)
        save_kept_approval(ports, team, zone, change_id, current, kept, previous)
    ready_to_builder(team, zone, change_id, current, landing_membership.landing_when(ports, team, zone, current))


def commit_on_base(ports: LandingPorts, team: Team, commit: str, what: str) -> bool:
    """Whether commit is on the team's base branch (git merge-base --is-ancestor against refs/heads/<base>, base from
    the manifest, main by default): exit 0 is True and 1 is False. Any other exit is a read that cannot answer, so it
    is refused (die, exit 1) as `<what>: cannot tell whether <commit> is on <base>: ...` with git's first stderr
    line, never taken as either answer. It takes no lock: callers hold the approvals lock around it, and that flock is
    not re-entrant."""
    base = team.m.get("base", "main")
    r = git(ports, team.repo, "merge-base", "--is-ancestor", commit, f"refs/heads/{base}", check=False)
    if r.returncode in (0, 1):
        return r.returncode == 0
    detail = r.stderr.strip().splitlines()
    die(
        ports,
        f"{what}: cannot tell whether {commit} is on {base}: git merge-base exited {r.returncode}"
        + (f": {detail[0]}" if detail else ""),
        1,
    )
