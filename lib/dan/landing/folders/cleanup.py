from __future__ import annotations

from pathlib import Path

from dan.landing.folders.changes import own_work_tree, uncommitted
from dan.landing.folders.contained_in_tip import contained_in_tip
from dan.landing.folders.folder_present import folder_present
from dan.landing.folders.forget_missing import forget_missing
from dan.landing.folders.keep_joined_tip import keep_joined_tip
from dan.landing.folders.release_closed_requests import release_closed_requests
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.request_worktree import request_worktree
from dan.landing.folders.retirement import retire_request
from dan.landing.folders.zone_push_fault import zone_push_fault
from dan.landing.shared.commands import git
from dan.landing.shared.records import open_records
from dan.landing.shared.refused_exit import RefusedExit
from dan.model.errors import JjError
from dan.model.text_without_credentials import text_without_credentials
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def close_joined_requests(ports: LandingPorts, team: Team, zone: str, tip: str, branch: str, evidence: dict) -> bool:
    """Close each joined request of the zone whose last joined commit tip holds: its record keeps that commit and the
    evidence, and its folder is removed. False when a closed request's folder is kept. A request tip does not hold
    stays open, with one fault line when its folder is gone."""
    all_removed = True
    for _, rec in open_records(ports, team):
        if rec.get("zone") != zone or "joined" not in rec:
            continue
        joined = rec.get("joined_tip", "")
        if contained_in_tip(ports, team, rec, joined, tip):
            rec["closed"] = {"joined": joined, **evidence}
            rec.pop("push_pending", None)
            ports.emit(f"closed {rec['wo']}: {branch} {tip}")
            release_closed_requests(ports, team, [rec])
            all_removed &= _finish(ports, team, rec, tip)
        elif not folder_present(ports, Path(rec["tree"])):
            reason = f"zone-push-uncontained {rec['wo']}: folder gone and {tip} lacks {joined or 'its joined commit'}"
            zone_push_fault(ports, team, f"coord-{zone}", reason)
            ports.emit(reason)
    return all_removed


def _finish(ports: LandingPorts, team: Team, rec: dict, tip: str) -> bool:
    """Remove the closed request's folder, close its feature child and retire its record; a folder that stays is
    named with its reason and leaves the child's cleanup pending."""
    reason = _keep_reason(ports, team, rec, tip)
    if reason is not None:
        wo, reason = rec["wo"], text_without_credentials(" ".join(reason.split()))
        ports.emit(f"kept {wo}: {reason}; folder-remove {wo} removes it")
        zone_push_fault(ports, team, f"coord-{rec['zone']}", f"zone-push-kept {wo}: {reason}")
    ports.features.close(rec["wo"], clean_failed=False if reason is None else reason)
    retire_request(ports, team, rec, "zone-push", quiet=True, kept=reason is not None)
    return reason is None


def _keep_reason(ports: LandingPorts, team: Team, rec: dict, tip: str) -> str | None:
    """Remove the folder, or say why it stays."""
    tree = Path(rec["tree"])
    try:
        if not folder_present(ports, tree):
            rec["closed"]["folder"] = "already removed"
            forget_missing(ports, team, rec, tree)
            return None
        request_worktree(ports, team.repo, tree, rec["zone"], rec["workspace"])
        if not own_work_tree(ports, tree):
            return f"cannot check for changes in {tree}"
        if dirty := uncommitted(ports, rec, except_records=True):
            return f"unsaved changes: {dirty}"
        if not contained_in_tip(ports, team, rec, git(ports, tree, "rev-parse", "HEAD").stdout.strip(), tip):
            return f"it holds a commit {tip} lacks"
        keep_joined_tip(ports, team, rec)
        remove_request_tree(ports, team, rec, drop=True)
    except (JjError, OSError) as error:
        return str(error)
    except RefusedExit as error:
        return f"exit {error.code}: {error.message}"
    except SystemExit:
        return f"{tree} is still there"
    return None
