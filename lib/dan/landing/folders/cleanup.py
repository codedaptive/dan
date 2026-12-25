from __future__ import annotations

from pathlib import Path

from dan.landing.folders.changes import own_work_tree, uncommitted
from dan.landing.folders.keep_joined_tip import keep_joined_tip
from dan.landing.folders.missing_folder import missing_folder
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.request_worktree import request_worktree
from dan.landing.folders.retirement import retire_request
from dan.landing.folders.ting_index import forget_gone_folder
from dan.landing.folders.zone_push_fault import zone_push_fault
from dan.landing.shared.commands import git
from dan.landing.shared.records import open_records
from dan.model.errors import JjError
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
        if _contained(ports, team, rec, joined, tip):
            rec["closed"] = {"joined": joined, **evidence}
            ports.emit(f"closed {rec['wo']}: {branch} {tip}")
            all_removed &= _finish(ports, team, rec, tip)
        elif not _present(ports, Path(rec["tree"])):
            reason = f"zone-push-uncontained {rec['wo']}: folder gone and {tip} lacks {joined or 'its joined commit'}"
            zone_push_fault(ports, team, f"coord-{zone}", reason)
            ports.emit(reason)
    return all_removed


def _contained(ports: LandingPorts, team: Team, rec: dict, joined: str, tip: str) -> bool:
    """tip holds the joined commit, or, after a zone move replayed it, a patch-equal copy of each own commit."""
    if not joined:
        return False
    if not git(ports, team.repo, "merge-base", "--is-ancestor", joined, tip, check=False).returncode:
        return True
    boundary = rec.get("zone_boundary") or rec.get("base")
    if not boundary:
        return False
    cherry = git(ports, team.repo, "cherry", tip, joined, boundary, check=False)
    return not cherry.returncode and not any(line.startswith("+") for line in cherry.stdout.splitlines())


def _finish(ports: LandingPorts, team: Team, rec: dict, tip: str) -> bool:
    """Remove the closed request's folder and retire its record; a folder that stays is named with its reason."""
    reason = _keep_reason(ports, team, rec, tip)
    if reason is not None:
        wo, reason = rec["wo"], " ".join(reason.split())
        ports.emit(f"kept {wo}: {reason}; folder-remove {wo} removes it")
        zone_push_fault(ports, team, f"coord-{rec['zone']}", f"zone-push-kept {wo}: {reason}")
    retire_request(ports, team, rec, "zone-push", quiet=True, kept=reason is not None)
    return reason is None


def _keep_reason(ports: LandingPorts, team: Team, rec: dict, tip: str) -> str | None:
    """Remove the folder, or say why it stays."""
    tree = Path(rec["tree"])
    try:
        if not _present(ports, tree):
            rec["closed"]["folder"] = "already removed"
            _forget_missing(ports, team, rec, tree)
            return None
        request_worktree(ports, team.repo, tree, rec["zone"], rec["workspace"])
        if not own_work_tree(ports, tree):
            return f"cannot check for changes in {tree}"
        if dirty := uncommitted(ports, rec, except_records=True):
            return f"unsaved changes: {dirty}"
        if not _contained(ports, team, rec, git(ports, tree, "rev-parse", "HEAD").stdout.strip(), tip):
            return f"it holds a commit {tip} lacks"
        keep_joined_tip(ports, team, rec)
        remove_request_tree(ports, team, rec, drop=True)
    except (JjError, OSError) as error:
        return str(error)
    except SystemExit:
        return f"{tree} is still there"
    return None


def _forget_missing(ports: LandingPorts, team: Team, rec: dict, tree: Path) -> None:
    """Drop what is still registered for a folder that is already gone."""
    registered = missing_folder(ports, team, rec, tree, force=True, drop=True)
    remove_request_tree(ports, team, rec, drop=registered, force=True)
    forget_gone_folder(ports, team.repo, tree)


def _present(ports: LandingPorts, tree: Path) -> bool:
    return ports.files.exists(tree) or ports.files.is_link(tree)
