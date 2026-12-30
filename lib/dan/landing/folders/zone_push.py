from __future__ import annotations

from functools import partial
from pathlib import Path

from dan.landing.features.close_child import close_child
from dan.landing.features.resolve_absent_cleanups import resolve_absent_cleanups
from dan.landing.folders.changes import live_cwd_pid, own_work_tree, uncommitted
from dan.landing.folders.holds_more import holds_more
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.kept_on_failure import kept_on_failure
from dan.landing.folders.record_zone_orders import record_zone_orders
from dan.landing.folders.remote_push import push_to_remote
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.request_branch_tip import request_branch_tip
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


def land_zone(ports: LandingPorts, team: Team, zone: str, commit: str) -> int:
    """Push the zone's passing commit, read it back, then finish its joined requests and remove contained agent copies
    (SPEC v5.5 §30, §17A step 3). Only a "removed" request loses its branch and records, leaving its landed.log row.
    0: landed, or no [land] zone_remote (nothing removed). NOT_LANDED: push or read-back failed, nothing removed."""
    if not team.c("zone_remote", None):
        _report_unset(ports, team, zone)
        return 0
    held = _held_requests(ports, team, zone, commit)
    finish = record_zone_orders(ports, team, zone, commit, held)
    try:
        ref, sha = push_to_remote(ports, team, zone, commit, to_zone=True)
    except GitError as error:
        _report_failure(team, zone, error)
        return NOT_LANDED
    resolve_absent_cleanups(ports, team, zone)
    for rec in held:
        with kept_on_failure(ports, partial(kept_line, rec["wo"])):
            if not finish(rec, ref, sha, partial(remove_request_tree, ports, team, rec)):
                continue
            from dan.model.close_disposition import CloseDisposition
            saved = rec["verified_close"]
            payload = {k: v for k, v in (("error", saved["error"]), ("kept", tuple(saved.get("kept", ())))) if v}
            close_child(ports, team, rec, disposition=CloseDisposition(saved["kind"], **payload))
            if saved["kind"] == "clean-failed":
                ports.emit(kept_line(rec["wo"], saved["error"]), file=ports.stderr())
            elif saved["kind"] == "removed":
                _remove_request(ports, team, rec, saved["revision"], folder=False)
                team.log({"time": now(ports), "landed": rec["wo"], "zone": zone, "commit": saved["revision"],
                          "ref": saved["ref"], "sha": saved["sha"], **({"done": rec["done"]} if "done" in rec else {})})
                _remove_records(ports, team, rec["wo"])
    _remove_copies(ports, team, zone, commit)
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


def _held_requests(ports: LandingPorts, team: Team, zone: str, commit: str) -> list[dict]:
    """Joined requests whose branch commit holds, or with a saved proof, is gone or held by the proof's revision."""
    held = []
    for _, rec in open_records(ports, team):
        if rec.get("zone") != zone or "joined" not in rec:
            continue
        with kept_on_failure(ports, partial(kept_line, rec["wo"])):
            if saved := rec.get("verified_close"):
                _contained_branch(ports, team, rec, saved["revision"])
            elif not _contained_branch(ports, team, rec, commit):
                raise JjError(f"it has no branch req/{zone}/{rec['workspace']} to check against {commit}")
            held.append(rec)
    return held


def _contained_branch(ports: LandingPorts, team: Team, rec: dict, commit: str) -> str | None:
    """The request's branch when commit carries its work, or None when there is no branch. Its work is carried when it
    shares history with commit and each of its commits is in commit or has a patch-equivalent there. Any other branch
    raises JjError, as does one with a merge commit commit does not contain, since a merge has no patch to compare."""
    history, repo = ports.git_history, str(team.repo)
    branch, tip = request_branch_tip(ports, team, rec)
    if not tip:
        return None
    if not history.merge_bases(repo, commit, tip, first=True) or holds_more(ports, team, rec, commit, tip):
        raise JjError(f"{branch} at {tip} holds commits {commit} does not")
    return branch


def _remove_request(ports: LandingPorts, team: Team, rec: dict, commit: str, *, folder: bool = True) -> None:
    if folder:
        remove_request_tree(ports, team, rec)
    if branch := _contained_branch(ports, team, rec, commit):
        ports.git_history.delete_branch(str(team.repo), branch)


def _remove_records(ports: LandingPorts, team: Team, wo: str) -> None:
    ports.files.remove(team.dir / "checks" / f"{wo}.jsonl", missing_ok=True)
    ports.files.remove(team.wo_file(wo), missing_ok=True)


def _remove_copies(ports: LandingPorts, team: Team, zone: str, commit: str) -> None:
    """Remove the zone's agent copies: the unjoined requests a session's agents were cut, named agent-<id>."""
    for _, rec in open_records(ports, team):
        if rec.get("zone") != zone or not rec["wo"].startswith("agent-") or "joined" in rec:
            continue
        with kept_on_failure(ports, partial("kept agent copy {}: {}".format, rec["wo"])):
            if reason := _copy_in_use(ports, rec, commit):
                raise JjError(reason)
            _remove_request(ports, team, rec, commit)
            _remove_records(ports, team, rec["wo"])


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
