from __future__ import annotations

from dan.landing.folders.checkpoint_remote import checkpoint_remote
from dan.landing.folders.local_remote import LocalRemote
from dan.landing.folders.cleanup import close_joined_requests
from dan.landing.folders.git_error_reason import git_error_reason
from dan.landing.folders.remote_outcome import remote_outcome
from dan.landing.folders.save_push_checkpoint import NOT_PUSHED
from dan.landing.folders.zone_push_fault import zone_push_fault
from dan.landing.folders.zone_push_ref import zone_push_ref
from dan.landing.moves.zone_base import zone_base
from dan.landing.shared.commands import git
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

KEPT = 6
_NOT_FORWARD = ("non-fast-forward", "fetch first", "[rejected]")


class _PushFailed(Exception):
    def __init__(self, owner: str, reason: str) -> None:
        super().__init__(reason)
        self.owner = owner


def zone_push(ports: LandingPorts, team: Team, zone: str, zit_commit: str, tip: str) -> int:
    """Push the zone's tested tip to the checkpoint remote, read it back, then close the joined requests it holds.
    With the remote turned off one line names the manifest key and the requests close on the local tip. Exit 0: every
    closed folder is removed, 6: a closed request's folder is kept, 7: the remote is local or not configured, or the
    push or its read-back failed (one fault line), and nothing is closed."""
    branch, evidence = f"zone/{zone}", {"zit": zit_commit}
    try:
        remote = checkpoint_remote(ports, team)
        if remote is None:
            cause = "local_only" if team.m.get("local_only") else "heads_remote none"
            ports.emit(f"zone-push {zone}: no remote ({cause}); local close on {tip}")
        else:
            _require_configured(ports, team, zone, remote, tip)
            branch = _push(ports, team, zone, remote, tip)
            evidence |= {"remote": remote, "branch": branch, "pushed": tip, "read_back": tip}
            ports.emit(f"zone-push {zone}: pushed {tip} to {remote} {branch}")
    except LocalRemote as error:
        return _failed(ports, team, "creator", f"zone-push-no-remote {error}")
    except _PushFailed as error:
        return _failed(ports, team, error.owner, str(error))
    return 0 if close_joined_requests(ports, team, zone, tip, branch, evidence) else KEPT


def _failed(ports: LandingPorts, team: Team, owner: str, reason: str) -> int:
    zone_push_fault(ports, team, owner, reason)
    ports.emit(reason)
    return NOT_PUSHED


def _require_configured(ports: LandingPorts, team: Team, zone: str, remote: str, tip: str) -> None:
    if ":" in remote.partition("/")[0] or git(ports, team.repo, "config", "--get", f"remote.{remote}.url",
                                                check=False).stdout.strip():
        return
    key = f"heads_remote {remote}" if str(team.m.get("heads_remote") or "").strip() else remote
    branch = zone_push_ref(team.m.get("base", "main"), zone)
    raise _PushFailed("creator", f"zone-push-unreachable {key} {branch} {tip}: no such remote")


def _push(ports: LandingPorts, team: Team, zone: str, remote: str, tip: str) -> str:
    """Fast-forward the zone's branch, or its replay branch when git refuses that, and return the branch that reads
    back as tip."""
    develop = team.m.get("base", "main")
    branch = zone_push_ref(develop, zone)
    refusal = _refusal(ports, team, remote, branch, tip)
    if refusal and any(mark in refusal for mark in _NOT_FORWARD):
        base = zone_base(ports, team, zone)
        if base is None:
            raise _PushFailed("land", f"zone-push-no-base {remote} {branch} {tip}: {refusal}")
        branch = zone_push_ref(develop, zone, base)
        refusal = _refusal(ports, team, remote, branch, tip)
    if refusal:
        outcome = remote_outcome(refusal)
        raise _PushFailed("land" if outcome == "failed" else "creator",
                          f"zone-push-{outcome} {remote} {branch} {tip}: {refusal}")
    _read_back(ports, team, remote, branch, tip)
    return branch


def _refusal(ports: LandingPorts, team: Team, remote: str, branch: str, tip: str) -> str | None:
    try:
        ports.git_history.push_ref(str(team.repo), remote, f"refs/heads/{branch}", tip)
    except GitError as error:
        return git_error_reason(error)
    return None


def _read_back(ports: LandingPorts, team: Team, remote: str, branch: str, tip: str) -> None:
    ref = f"refs/heads/{branch}"
    label = f"zone-push-read-back {remote} {branch} {tip}"
    try:
        held = ports.git_history.remote_refs(str(team.repo), remote, (ref,)).get(ref)
    except GitError as error:
        reason = git_error_reason(error)
        owner = "creator" if remote_outcome(reason) == "unreachable" else "land"
        raise _PushFailed(owner, f"{label}: {reason}") from error
    if held != tip:
        raise _PushFailed("land", f"{label}: the remote holds {held or 'no such branch'}")
