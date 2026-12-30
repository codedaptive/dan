from __future__ import annotations

from functools import partial
from pathlib import Path

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.resolve_absent_cleanups import resolve_absent_cleanups
from dan.landing.folders.changes import live_cwd_pid, own_work_tree, uncommitted
from dan.landing.folders.has_zone_readback import has_zone_readback
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.kept_on_failure import kept_on_failure
from dan.landing.folders.record_zone_orders import record_zone_orders
from dan.landing.folders.remote_push import push_to_remote
from dan.landing.folders.zone_order_close import ZoneOrderClose
from dan.landing.review.records import read_landing_rows
from dan.landing.shared.commands import NOT_LANDED, now
from dan.landing.shared.records import open_records
from dan.landing.shared.seat_recipient import seat_recipient
from dan.landing.shared.timed_out import timed_out
from dan.model.errors import GitError, JjError, ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_SETUP_CAUSES = ("authentication failed", "could not read from remote", "does not appear to be a git repository",
                 "permission denied")


def land_zone(ports: LandingPorts, team: Team, zone: str, commit: str, *, resumed: bool = False) -> int:
    """Push the zone's passing commit, read it back, then finish its joined requests and remove contained agent copies
    (SPEC v5.5 §30, §17A step 3). Only a "removed" request loses its branch and records, leaving its landed.log row.
    0: landed, or no [land] zone_remote (nothing removed). NOT_LANDED: push or read-back failed, nothing removed."""
    close = ZoneOrderClose(ports, team, zone)
    with close.resume(already=resumed) as covered:
        if covered_tip(close, covered, commit):
            return 0
        if not team.c("zone_remote", None):
            _report_unset(ports, team, zone)
            return 0
        with record_zone_orders(close, commit, _held_requests(close, commit)) as finish:
            try:
                ref, sha = push_to_remote(ports, team, zone, commit, to_zone=True)
            except GitError as error:
                _report_failure(team, zone, error)
                return NOT_LANDED
            finish(ref, sha)
        resolve_absent_cleanups(ports, team, zone)
        _remove_copies(close, commit)
        print(f"land {zone}: landed on {ref} at {sha}")
        return 0


def _report_unset(ports: LandingPorts, team: Team, zone: str) -> None:
    line = f"land {zone}: not landed: [land] zone_remote is not set in the manifest; joined folders stay"
    ports.emit(line, file=ports.stderr())
    if any(row.get("zone_remote_unset") == zone for row in read_landing_rows(team, ports=ports)):
        return
    team.notify(seat_recipient(team.m, "orc"), "NOTE", line)
    team.log({"time": now(ports), "zone_remote_unset": zone})


def _report_failure(team: Team, zone: str, error: GitError) -> None:
    git_line = " ".join(str(error).split())
    deadline = timed_out(error)
    cause = f"git remote call {deadline} ({git_line})" if deadline else git_line
    line = f"land {zone}: not landed: {cause}; nothing removed; retries on the next pass"
    print(line)
    team.notify(seat_recipient(team.m, "orc"), "NOTE", line)
    if not deadline and any(setup in git_line.casefold() for setup in _SETUP_CAUSES):
        team.notify("creator", "NOTE", line)


def covered_tip(close: ZoneOrderClose, covered: set[str], commit: str) -> bool:
    if commit not in covered:
        return False
    if not getattr(close.ports, "promotion_store", None):
        return True
    for candidate in _held_requests(close, commit):
        wo = candidate["wo"]
        with close.independent(), close.locked(wo) as rec:
            if "joined" not in rec or has_zone_readback(rec):
                continue
            if close.state(wo) == "open":
                refuse_feature(close.ports, f"proof-unavailable {wo}: saved verified close proof at {commit}",
                               "proof-unavailable")
    return True


def _held_requests(close: ZoneOrderClose, commit: str) -> list[dict]:
    ports, team, zone = close.ports, close.team, close.zone
    held = []
    for _, rec in open_records(ports, team):
        if rec.get("zone") != zone or "joined" not in rec or has_zone_readback(rec):
            continue
        with kept_on_failure(ports, partial(kept_line, rec["wo"])):
            if not close.contained_branch(rec, commit):
                raise JjError(f"it has no branch req/{zone}/{rec['workspace']} to check against {commit}")
            held.append(rec)
    return held


def _remove_copies(close: ZoneOrderClose, commit: str) -> None:
    """Remove the zone's agent copies: the unjoined requests a session's agents were cut, named agent-<id>."""
    ports, team, zone = close.ports, close.team, close.zone
    for _, rec in open_records(ports, team):
        if rec.get("zone") != zone or not rec["wo"].startswith("agent-") or "joined" in rec:
            continue
        with kept_on_failure(ports, partial("kept agent copy {}: {}".format, rec["wo"])):
            if reason := _copy_in_use(ports, rec, commit):
                raise JjError(reason)
            close.remove_request(rec, commit)


def _copy_in_use(ports: LandingPorts, rec: dict, commit: str) -> str | None:
    """Why an agent copy must stay, or None only when commit holds its work, it is clean, and the lookup found no
    process in it."""
    history, tree = ports.git_history, Path(rec["tree"])
    if not own_work_tree(ports, tree):
        return "git does not read it as its own work tree"
    if not history.is_ancestor(str(tree), history.resolve(str(tree)), commit):
        return f"it holds commits {commit} does not"
    if uncommitted(ports, rec):
        return "it has uncommitted changes"
    try:
        pid = live_cwd_pid(ports, tree)
    except ProcessError as error:
        return f"live processes not checked: {error}"
    return f"process {pid} runs in it" if pid else None
