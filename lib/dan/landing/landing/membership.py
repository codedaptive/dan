from __future__ import annotations

from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.approval.verify as approval_verify
import dan.landing.folders.membership as folders_membership
import dan.landing.landing.blast as landing_blast
import dan.landing.landing.documentation as landing_documentation
import dan.landing.landing.set_unapproved as landing_set_unapproved
import dan.landing.moves.locks as moves_locks
from dan.landing.approval.records import approval_record
from dan.landing.approval.retention import kept_approval, save_kept_approval
from dan.landing.documents.docs_seat_refusal import docs_seat_refusal
from dan.landing.features.feature_unit import feature_unit
from dan.landing.features.store import FeatureStore
from dan.landing.land_files import INTEGRATION_FOLDER
from dan.landing.reach.dependencies import reach
from dan.landing.reach.paths import changed_files
from dan.landing.records.notices import ready_to_builder
from dan.landing.records.record_result import record_result
from dan.landing.shared.commands import out
from dan.paths.testfile_rules import is_test_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def squash_member_subjects(ports: LandingPorts, team: Team, origin: str, key: str) -> list[str]:
    """The subjects of the commits origin..key, from git log in the team repository."""
    return ports.history_git(["log", "--format=%s", f"{origin}..{key}"], team.repo).stdout.splitlines()


def docs_seat_squash(ports: LandingPorts, team: Team, zone: str, subjects: list[str], made) -> bool:
    """Approve an eligible docs squash and send the builder READY (SPEC v5.5 §26 step 3)."""
    if docs_seat_refusal(ports, team, subjects, made) is not None:
        return False
    approve_docs_seat(ports, team, zone, made)
    return True


def approve_docs_seat(ports: LandingPorts, team: Team, zone: str, made) -> None:
    commit = made.commit_id
    with moves_locks.approvals_lock(ports, team):
        approval_storage.save_approval(
            ports, team, zone, commit, "docs-seat", approval_storage.approved_commit(ports, team, zone)
        )
        record_result(ports, team, "approval", "pass", commit, zone, "codeteam-land", [f"land/approvals/{commit}.json"])
    ports.emit(f"approved {made.change_id} {commit} by the landing tool (docs, no review)")
    ready_to_builder(team, zone, made.change_id, commit, landing_when(ports, team, zone, commit))


def carry_squash_approval(ports: LandingPorts, team: Team, zone: str, made, approved: str | None) -> None:
    """Carry the zone's approval at approved, read before a rework, to the reworked squash made (SPEC v5.5 §7 step 4):
    when made was made after the approval and kept_approval keeps it, re-record it under the approvals lock, if the
    approval still names approved there, and send the builder READY; no message goes to Kong. Otherwise print why it
    was not carried. No approval held prints nothing."""
    if approved is None:
        return
    current = made.commit_id
    if not approval_verify.made_after_approval(
        ports, team, approval_record(ports, team, zone, approved) or {}, current
    ):
        ports.emit(f"approval not carried: {current} is not shown made after its approval at {approved}; review it")
        return
    kept = kept_approval(ports, team, zone, approved, current)
    if kept is None:
        ports.emit(f"approval not carried: {made.change_id} changed since its approval at {approved}; review it")
        return
    with moves_locks.approvals_lock(ports, team):
        if approval_storage.approved_commit(ports, team, zone, approved) != approved:
            ports.emit(f"approval not carried: its approval at {approved} was dropped; review it")
            return
        save_kept_approval(ports, team, zone, made.change_id, current, kept, approved)
    ports.emit(f"approval carried: {made.change_id} {current} keeps its approval at {approved}")
    ready_to_builder(team, zone, made.change_id, current, landing_when(ports, team, zone, current))


def crosses_zones(ports: LandingPorts, team: Team, zone: str, commit: str) -> bool:
    """Whether the squash at commit reaches a zone other than zone (SPEC v5.5 §8, "A squash that crosses no zone lands
    at once"): never when it is comment-only, else when reach over its diff against its parent names another zone. The
    tree read is the integration folder, as G7 reads it, or the team repository before that folder is made."""
    if landing_documentation.comment_only_squash(ports, team, commit):
        return False
    folder = team.root / INTEGRATION_FOLDER
    tree = folder if ports.files.exists(folder) else team.repo
    zones = reach(ports, team, tree, changed_files(ports, tree, f"{commit}^", commit), base=f"{commit}^")
    return any(other != zone for other in zones)


def landing_when(ports: LandingPorts, team: Team, zone: str, commit: str) -> str:
    """When the approved squash at commit lands, for the builder's READY. A member of a landing set (SPEC v5.5 §17
    steps 5-6), crossing zones or not, lands with its set, once no member waits for its approval (set_unapproved).
    A squash in an open feature (§17A) lands with its feature. Any other squash (§8) lands at once when it crosses no
    zone (crosses_zones), else possibly with a squash about to be approved."""
    held = folders_membership.landing_set(ports, team, zone)
    if held is not None:
        waiting = landing_set_unapproved.set_unapproved(ports, team, held)
        if waiting:
            return f"it waits for {', '.join(waiting)} in set {held['name']}: it lands together with them"
        return f"its set {held['name']} is approved: it lands together with its set"
    if features := FeatureStore(ports, team).read():
        if parents := feature_unit(features, ports.history.resolve_revision(team.repo, commit)[0])[0]:
            return (f"it lands together with feature {', '.join(parents)}, once that is parent_ready and all its "
                    "squashes are approved")
    if crosses_zones(ports, team, zone, commit):
        return "it crosses zones: it may wait for a squash about to be approved"
    return "it crosses no zone: land it now"


def landing_list(ports: LandingPorts, team: Team, folder: Path, base: str, position: str) -> list[str]:
    """Print what the landing changed for G7, under one line naming the tool that answered or why none did, and
    return the paths it reaches: the changed files, plus, when landing_blast answers from the integration folder's
    ccting or CodeGraph index, the files of their dependents that are not
    test files (is_test_file with the team's test_globs), each path once in that order. A dependent test file is
    left out because by path a changed test file reaches only the zones that own it, every one on a tie (R-39; a
    file matching a [land.contracts] pattern also reaches that pattern's consumers), while reach already brings in
    the zones that call a changed package."""
    files = [f for f in out(ports, team.repo, "diff", "--name-only", base, position).splitlines() if f]
    label, blast = landing_blast.landing_blast(ports, team, folder, base)
    if blast is None:
        ports.emit(f"{label}: changed files listed instead")
        for path in files:
            ports.emit(f"  {path}")
        return files
    lines, dependents = blast
    ports.emit(f"changed functions and their callers ({label} blast):")
    for line in lines:
        ports.emit(line)
    globs = team.c("test_globs", [])
    return list(dict.fromkeys([*files, *(d for d in dependents if not is_test_file(d, globs))]))


def landing_members(rec: dict) -> list[dict]:
    """The landings a waiting record holds, in approval order: a batch record's "batch" members (SPEC v5.5 §8), or
    the record itself when one squash landed."""
    return rec["batch"] if "batch" in rec else [rec]


def landed_member(rec: dict, change_id: str, published: set[str] | frozenset[str] = frozenset()) -> dict | None:
    """The waiting member with this change ID, unless it has already published."""
    if change_id in published:
        return None
    return next((m for m in landing_members(rec) if m["change_id"] == change_id), None)
