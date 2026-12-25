from __future__ import annotations

from pathlib import Path

import dan.landing.approval.returns as approval_returns
import dan.landing.approval.storage as approval_storage
import dan.landing.landing.integration as landing_integration
from dan.landing.approval.records import approval_files
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.review.publications import published_landed
from dan.landing.review.verdicts import guard_ledger
from dan.landing.shared.commands import die
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_NO_SQUASH = " names 0 squashes at refs/wuji/squash/"


def cmd_show(ports: LandingPorts, team, a):
    """The diff of the commit a.change resolves to, or with --since-approval only what changed since Kong last
    reviewed it (SPEC v5.5 §7.3-7.4, _reviewed). a.change is resolved once; the lines printed name it as given.
    When a.change names no squash at refs/wuji/squash/ (it was published), the diff of the one landed commit its
    published rows name (published_landed, which exits 5 when they name none or several) against its first parent."""
    require_v55(ports, "show", team)
    with jj_failures(ports, f"show {a.change}"):
        try:
            change_id, commit = ports.history.resolve_revision(team.repo, a.change)
        except JjError as e:
            if _NO_SQUASH not in str(e):
                raise
            landed = published_landed(ports, team, a.change)
            ports.emit(ports.history_git(["diff", f"{landed}^", landed], team.repo).stdout, end="")
            return
        reviewed = _reviewed(ports, team, a.change, change_id, commit) if a.since_approval else None
        ports.emit(ports.history.show(team.repo, commit, approved=reviewed), end="")


def _reviewed(ports: LandingPorts, team: Team, change: str, change_id: str, commit: str) -> str:
    """The commit Kong last reviewed: the approved commit of the zone whose squash out is at commit (zone_at_commit),
    or, when no zone's is (a published or withdrawn squash), the commit of an approval record at commit, published
    or not (approval_files); else the commit he sent the change back at. A send-back removes the approval, so an
    approval that exists is always the newer review. Neither: die, "no approval recorded"."""
    zone = landing_integration.zone_at_commit(ports, team, commit, None)
    approved = (
        approval_storage.approved_commit(ports, team, zone, commit)
        if zone is not None
        else next((r["commit_id"] for _, r in approval_files(ports, team) if r.get("commit_id") == commit), None)
    )
    reviewed = approved or approval_returns.sent_back_commit(ports, team, change_id)
    if reviewed is None:
        die(ports, f"show {change}: no approval recorded")
    return reviewed


def cmd_fix_folder(ports: LandingPorts, team, a):
    """Cut Kong's fix folder on the current commit of the change a.change names (a change ID or a commit ID of it),
    holding the paths of the zone whose squash out is at that commit (zone_at_commit), beside the guard's ledger (else in
    exchange/<guard>), and print it with the next steps. A docs request's squash is no zone's: die (exit 5) with
    `no zone's squash out is at <commit>`. The parent folder is made only once the
    change, its zone and the zone's paths are found. A refusal before the workspace is added leaves no fix folder; a
    failure after it (a failed sparse set, or the read of the folder's commit) leaves the folder and its workspace;
    and fix_folder can leave a parent folder this made empty. When a.change is neither a
    prefix of the change nor of its current commit, a line says the folder is on the current commit, which Kong
    reviews again before approving. The next steps printed: save the fix in the folder, `approve <change> <reviewed>
    --with-fix <name>`, then `fold <zone> --fix <name>`, which folds the fix into the squash and removes the folder."""
    require_v55(ports, "fix-folder", team)
    what = f"fix-folder {a.change}"
    with jj_failures(ports, what):
        change, current = ports.history.current_commit(team.repo, a.change)
        zone = landing_integration.zone_at_commit(ports, team, current, what)
        if zone.startswith("docs:"):
            die(ports, f"{what}: no zone's squash out is at {current}")
        paths = zone_folder_paths(ports, team, zone)
        ledger = guard_ledger(team, ports=ports)
        parent = (
            Path(ports.files.expanduser(ledger)).parent
            if ledger
            else team.root / "exchange" / team.c("kong", team.m.get("guard", "Kong"))
        )
        ports.files.ensure_folder(parent)
        change, commit, folder, name = ports.history.fix_folder(team.repo, parent, change, paths)
    ports.emit(f"folder: {folder}")
    ports.emit(f"workspace: {name}")
    ports.emit(f"commit: {commit}")
    ports.emit(f"change: {change}")
    if not change.startswith(a.change) and not commit.startswith(a.change):
        ports.emit(
            f"{a.change} is not the change's current commit; the folder is on {commit}: review it again before "
            "approving"
        )
    ports.emit(f"next: save the fix in {folder}, approve with it, then fold it (the fold removes the folder):")
    ports.emit(f"codeteam-land <manifest> approve {change} <reviewed> --with-fix {name}")
    ports.emit(f"codeteam-land <manifest> fold {zone} --fix {name}")
