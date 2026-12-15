from __future__ import annotations

from pathlib import Path

from dan.landing.folders.changes import own_work_tree, save_unsaved_diff, uncommitted
from dan.landing.folders.guards import require_v55
from dan.landing.folders.retirement import (
    gone_workspace,
    mark_removed,
    retire_gone_workspace,
    retire_request,
    retired_folder_record,
)
from dan.landing.folders.reviews import hold_reviews, read_reviews
from dan.landing.queue.entries import entry_path
from dan.landing.shared.cache import cache_shell
from dan.landing.shared.commands import die, git
from dan.landing.shared.findings import raise_security_findings
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def cmd_folder_remove(ports: LandingPorts, team, a):
    """Remove a request folder (remove_request_tree) and keep its record as <wo>.retired.json. With no live record, it also
    removes the folder of a retired record not yet removed, and records that in the retired record. Refused while
    queued, and unless --force for a missing folder, one with changes whose HEAD is in zone/<zone> (below), or one
    git cannot read as its own work tree (its changes cannot be checked). remove_request_tree removes the folder and dies, recording nothing, if it is
    still there afterwards; it also dies, keeping the folder, when the folder's guard file cannot be read for its
    security findings, and --force does not pass that. A folder gone_workspace names (a real directory with no .git
    entry) goes to retire_gone_workspace instead, with or without --force or --drop: it
    retires the record and deletes the folder only when it holds nothing but generated caches and build output
    (generated_cache).

    With --force and no --drop, a folder git reads as its own work tree that holds unsaved work (uncommitted, with
    except_records) is refused, with nothing saved or discarded, when its HEAD is not contained in its zone's branch
    zone/<zone> (its work never joined, so the removal would refuse it anyway). Otherwise that work is saved first,
    to the diff save_unsaved_diff writes under <land dir>/discarded/, whose path is printed; only then is the work
    inside its sparse paths discarded (git restore, then git clean), so the removal that follows finds nothing unsaved.

    With --drop (which needs a --reason), the folder must be a directory, even with --force: remove_request_tree
    runs Wuji's `folder remove --drop`, which removes a folder whose work never joined and keeps its tip under
    refs/wuji/dropped/; the reason is kept in the record as drop_reason."""
    if a.drop and a.reason is None:
        die(ports, "folder-remove --drop needs a --reason")
    require_v55(ports, "folder-remove", team)
    rec, retired = retired_folder_record(ports, team, a.wo)
    if entry_path(team, a.wo, ports=ports):
        die(ports, f"{a.wo} is queued: land-cancel it first")
    tree = Path(rec["tree"])
    if gone_workspace(ports, tree):
        retire_gone_workspace(ports, team, rec, retired)
        return
    if not ports.files.is_dir(tree):
        if a.drop:
            die(ports, f"{a.wo}: no folder at {tree}; nothing to drop")
        if not a.force:
            die(ports, f"{a.wo}: no folder at {tree}; --force removes the workspace and the record")
    elif not a.force:
        _refuse_changes(ports, a.wo, tree, rec)
    elif not a.drop:
        _save_and_discard(ports, team, a.wo, tree, rec)
    if a.drop:
        rec["drop_reason"] = a.reason
    try:
        remove_request_tree(ports, team, rec, drop=a.drop)
    except JjError as e:
        die(ports, f"folder-remove {a.wo}: {e}", 1)
    if retired is None:
        retire_request(ports, team, rec, "folder-remove")
        return
    # retire_request writes nothing when only a retired record exists, so the removal is recorded here; the
    # record keeps its retired and any retired_reason.
    mark_removed(ports, rec, retired)
    print(f"removed request folder {a.wo} ({rec['workspace']}) of retired record {retired.name}")


def _refuse_changes(ports: LandingPorts, wo, tree, rec):
    """Die when git does not read the folder as its own work tree (its changes cannot be checked), or when it has
    uncommitted changes."""
    if not own_work_tree(ports, tree):
        die(ports, f"{wo}: cannot check for changes in {tree}; --force removes it")
    dirty = uncommitted(ports, rec)
    if dirty:
        die(ports, f"{wo}: uncommitted changes in {tree}; --force saves them to a diff under discarded/ and "
                 f"discards them when its HEAD is in zone/<zone>, else --drop --reason drops them:\n{dirty[:800]}")


def _save_and_discard(ports: LandingPorts, team, wo, tree, rec):
    """Save the folder's unsaved work to a diff (save_unsaved_diff), then discard it inside the sparse paths. The diff
    is written before anything is discarded, so a failed write discards nothing. A folder git does not read as its
    own work tree, or one with no unsaved work, is left as it is. A folder with unsaved work whose HEAD is not
    contained in refs/heads/zone/<zone> (git merge-base --is-ancestor fails, as when the zone branch is missing) dies
    with code 1, as the removal's own refusal does, before anything is saved or discarded: Wuji's `folder remove`
    refuses a folder whose work never joined, and only --drop removes it."""
    if not own_work_tree(ports, tree) or not uncommitted(ports, rec, except_records=True):
        return
    zone = rec["zone"]
    if git(ports, tree, "merge-base", "--is-ancestor", "HEAD", f"refs/heads/zone/{zone}", check=False).returncode:
        die(ports, f"{wo}: its branch is not contained in zone/{zone}: its work never joined; nothing saved or "
                 f"discarded; --drop --reason removes it, keeping its tip and unsaved work under refs/wuji/dropped/", 1)
    print(f"{wo}: unsaved work saved to {save_unsaved_diff(ports, team, rec)}")
    paths = rec.get("paths") or ["."]
    git(ports, tree, "restore", "--source=HEAD", "--staged", "--worktree", "--", *paths)
    git(ports, tree, "clean", "-fd", "--", *paths)


def remove_request_tree(ports: LandingPorts, team: Team, rec: dict, *, drop: bool = False) -> None:
    """Remove the request folder rec["tree"], the ccwuji request folder named rec["workspace"]
    (codeteam_jj.remove_folder), or with drop, through Wuji's `ccwuji folder remove <tree> --drop`, which removes a folder
    whose branch is not contained in the zone and keeps its tip under refs/wuji/dropped/; a JjError from the removal
    propagates. The security findings and the failed reviews in the folder's guard file are read first
    (security_findings, review_fails); a guard file that cannot be read dies with the folder kept. A joined rec's
    findings are then held for the zone's next publish (hold_security_findings), before the removal, since a joined
    folder's code lands with the zone's next squash; the failed reviews, joined or not, are carried to
    <team.dir>/reviews/<zone>.jsonl (carry_review_fails) for findings-count's G2 count. A removal that raises or dies
    takes both back out. The zone tool's test records (each regular, non-symlink
    root-level `.test-record*` file) are deleted next, when the folder exists; a join does not carry an untracked one
    to the zone (a record the request's history tracks rides in the ccwuji join). A folder still there after the
    removal (or made again since, as a test run's cache) that is a real directory inside the team's wo/ folder holding
    only generated entries (cache_shell) is deleted here; any other is kept. If the folder is still there afterwards,
    this dies, so the caller records the removal only when this returns. Once it is gone, each finding is raised to the orchestrator (raise_security_findings); an unjoined folder was removed
    without a join, so no publish files its findings: they are raised only."""
    tree = Path(rec["tree"])
    findings, fails = read_reviews(ports, rec, tree)
    with hold_reviews(ports, team, rec, findings, fails) as states:
        if ports.files.is_dir(tree):
            # The zone tool's records, not work: they go before the folder's removal.
            for record in ports.files.glob(tree, '.test-record*'):
                if is_file(record, ports=ports) and not ports.files.is_link(record):
                    ports.files.remove(record)
        if drop:
            ports.history.wuji.remove(team.repo, tree, drop=True)
        else:
            ports.history.remove_folder(team.repo, rec["workspace"])
        if cache_shell(ports, tree) and ports.files.resolve(team.root / "wo") in ports.files.resolve(tree).parents:
            ports.files.remove_tree(tree)
        if ports.files.is_link(tree) or ports.files.exists(tree):
            die(ports, f"{rec['wo']}: {tree} is still there; nothing recorded")
    raise_security_findings(team, rec, findings, states)
