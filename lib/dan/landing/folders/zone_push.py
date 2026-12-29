from __future__ import annotations

from dan.landing.folders.checkpoint_remote import checkpoint_remote
from dan.landing.folders.local_remote import LocalRemote
from dan.landing.folders.cleanup import close_joined_requests
from dan.landing.folders.git_error_reason import git_error_reason
from dan.landing.folders.mark_push_pending import mark_push_pending
from dan.landing.folders.missing_remote import MissingRemote
from dan.landing.folders.remote_outcome import remote_outcome
from dan.landing.folders.save_push_checkpoint import NOT_PUSHED
from dan.landing.folders.zone_push_fault import zone_push_fault
from dan.landing.folders.zone_push_ref import zone_push_ref
from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.model.errors import GitError
from dan.model.text_without_credentials import text_without_credentials
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

KEPT = 6
_NOT_FORWARD = ("non-fast-forward", "fetch first", "[rejected]")


class _PushFailed(Exception):
    def __init__(self, owner: str, reason: str) -> None:
        super().__init__(reason)
        self.owner = owner


def zone_push(ports: LandingPorts, team: Team, zone: str, row: dict, tip: str) -> int:
    """Push the zone's tested tip to the checkpoint remote, read it back, then close the joined requests it holds.
    With the remote turned off one line names the manifest key and the requests close on the local tip. Exit 0: every
    closed folder is removed, 6: a closed request's folder is kept, 7: the remote is local or not configured, or the
    push or its read-back failed (one fault line), and nothing is closed; 5: the feature store failed during the
    close, and another zone-push finishes it."""
    branch = f"zone/{zone}"
    evidence = {"zit": row["commit"]}
    if "with" in row:
        evidence |= {"kind": "combined", "with": dict(row["with"])}
    else:
        evidence["kind"] = "standalone"
    try:
        remote = checkpoint_remote(ports, team)
        if remote is None:
            ports.emit(f"zone-push {zone}: no remote ({checkpoint_remote_reason(team.m)[1]}); local close on {tip}")
        else:
            mark_push_pending(ports, team, zone, tip)
            branch = _push(ports, team, zone, remote, tip)
            shown = text_without_credentials(remote)
            evidence |= {"remote": shown, "branch": branch, "pushed": tip, "read_back": tip}
            ports.emit(f"zone-push {zone}: pushed {tip} to {shown} {branch}")
    except LocalRemote as error:
        return _failed(ports, team, "creator", f"zone-push-no-remote {error}")
    except MissingRemote as error:
        branch = zone_push_ref(team.m.get("base", "main"), zone)
        return _failed(ports, team, "creator", f"zone-push-unreachable {error.label} {branch} {tip}: no such remote")
    except _PushFailed as error:
        return _failed(ports, team, error.owner, str(error))
    return 0 if close_joined_requests(ports, team, zone, tip, branch, evidence) else KEPT


def _failed(ports: LandingPorts, team: Team, owner: str, reason: str) -> int:
    reason = text_without_credentials(reason)
    zone_push_fault(ports, team, owner, reason)
    ports.emit(reason)
    return NOT_PUSHED


def _push(ports: LandingPorts, team: Team, zone: str, remote: str, tip: str) -> str:
    """Fast-forward the zone's branch, or its replay branch when git refuses that, or the replay branch named for the
    tip when that one is refused too, and return the branch that reads back as tip."""
    develop = team.m.get("base", "main")
    branch = zone_push_ref(develop, zone)
    refusal = _refusal(ports, team, remote, branch, tip)
    if _not_forward(refusal):
        base = _replay_base(ports, team, tip, develop)
        if base is None:
            raise _PushFailed("land", f"zone-push-no-base {remote} {branch} {tip}: {refusal}")
        for branch in (zone_push_ref(develop, zone, base), zone_push_ref(develop, zone, base, tip)):
            refusal = _refusal(ports, team, remote, branch, tip)
            if not _not_forward(refusal):
                break
    if refusal:
        outcome = remote_outcome(refusal)
        raise _PushFailed("land" if outcome == "failed" else "creator",
                          f"zone-push-{outcome} {remote} {branch} {tip}: {refusal}")
    _read_back(ports, team, remote, branch, tip)
    return branch


def _not_forward(refusal: str | None) -> bool:
    return refusal is not None and any(mark in refusal for mark in _NOT_FORWARD)


def _replay_base(ports: LandingPorts, team: Team, tip: str, develop: str) -> str | None:
    try:
        return next(iter(ports.git_history.merge_bases(str(team.repo), tip, develop, first=True)), None)
    except GitError:
        return None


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
