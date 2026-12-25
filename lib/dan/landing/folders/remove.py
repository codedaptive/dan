from __future__ import annotations

import re
from pathlib import Path

from dan.landing.folders.changes import own_work_tree, save_unsaved_diff, uncommitted, uncontained_tip
from dan.landing.folders.completion_clean import completion_clean
from dan.landing.folders.guards import require_landing
from dan.landing.folders.remote_push import push_to_remote
from dan.landing.folders.retirement import (
    gone_workspace,
    mark_removed,
    retire_gone_workspace,
    retire_request,
    retired_folder_record,
)
from dan.landing.folders.reviews import hold_reviews, read_reviews
from dan.landing.folders.ting_index import forget_folder
from dan.landing.shared.cache import cache_shell
from dan.landing.shared.commands import REFUSED, die
from dan.landing.shared.findings import raise_security_findings
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def cmd_folder_remove(ports: LandingPorts, team, a):
    """Retire a request only after its removal succeeds."""
    if a.drop and a.reason is None:
        die(ports, "folder-remove --drop needs a --reason")
    require_landing(ports, "folder-remove", team)
    rec, retired = retired_folder_record(ports, team, a.wo)
    tree = Path(rec["tree"])
    if gone_workspace(ports, tree):
        retire_gone_workspace(ports, team, rec, retired)
        return
    _refuse_changes(ports, a, tree, rec)
    try:
        options = {"drop": a.drop, "force": a.force}
        if checkpoint := _checkpoint(ports, team, tree, rec["zone"], a.wo):
            options["checkpoint"] = checkpoint
        remove_request_tree(ports, team, rec, **options)
    except JjError as e:
        die(ports, f"folder-remove {a.wo}: {e}", 1)
    if a.drop:
        rec["drop_reason"] = f"{a.reason}, {rec['drop_reason']}" if rec.get("drop_reason") else a.reason
    if retired is None:
        retire_request(ports, team, rec, "folder-remove")
        return
    mark_removed(ports, rec, retired)
    print(f"removed request folder {a.wo} ({rec['workspace']}) of retired record {retired.name}")


def _refuse_changes(ports: LandingPorts, a, tree: Path, rec: dict) -> None:
    if not ports.files.is_dir(tree):
        if a.drop:
            die(ports, f"{a.wo}: no folder at {tree}; nothing to drop")
        if not a.force:
            die(ports, f"{a.wo}: no folder at {tree}; --force removes the workspace and the record")
    if a.force:
        return
    if not own_work_tree(ports, tree):
        die(ports, f"{a.wo}: cannot check for changes in {tree}")
    dirty = uncommitted(ports, rec)
    if dirty:
        die(ports, f"{a.wo}: uncommitted changes in {tree}; --force saves them to a diff under discarded/ "
                   f"before removal:\n{dirty[:800]}")


def _checkpoint(ports: LandingPorts, team: Team, tree: Path, zone: str, wo: str) -> str | None:
    history = ports.git_history
    if not ports.files.is_dir(tree) or not history.inside_worktree(str(tree)):
        return None
    if ports.files.resolve(Path(history.root(str(tree)))) != ports.files.resolve(tree):
        return None
    tip = uncontained_tip(history, str(tree), zone, team.c("zone_remote", None))
    if not tip:
        return None
    ref, sha = push_to_remote(ports, team, zone, tip, to_zone=False)
    ports.emit(f"{wo}: unique work kept at {ref} {sha}")
    return ref


def _save_and_discard(ports: LandingPorts, team: Team, tree: Path, rec: dict) -> Path | None:
    """Remove untracked harness files and save other edits before cleaning the request's paths."""
    history = ports.git_history
    for name in (".lead-keep", "wait-pid.sh"):
        path = tree / name
        if ports.files.is_link(path) or not is_file(path, ports=ports):
            continue
        if not history.files(str(tree), paths=(name,)):
            ports.files.remove(path)
    if not uncommitted(ports, rec, except_records=True):
        return None
    saved = save_unsaved_diff(ports, team, rec)
    ports.emit(f"{rec['wo']}: unsaved work saved to {saved}")
    paths = tuple(rec.get("paths") or ["."])
    history.restore(str(tree), paths)
    history.clean(str(tree), paths)
    return saved


def _remove_folder(ports: LandingPorts, team: Team, rec: dict, tree: Path, *, force: bool, drop: bool,
                   checkpoint: str | None) -> None:
    forget_folder(ports, tree)
    saved = None
    if not drop:
        if force:
            saved = _save_and_discard(ports, team, tree, rec)
        try:
            ports.history.remove_folder(team.repo, rec["workspace"])
            return
        except JjError as error:
            zone, name = rec["zone"], rec["workspace"]
            refusal = f"branch req/{zone}/{name} is not contained in zone/{zone}"
            if not force or not re.search(rf"{re.escape(refusal)}(?=\.?$|[\s,;:])", str(error)):
                raise
    ports.history.wuji.remove(team.repo, tree, drop=True)
    if checkpoint:
        reason = f"tip kept at {checkpoint}"
        rec["drop_reason"] = f"{reason}, unsaved work at {saved}" if saved else reason


def _remove_test_records(ports: LandingPorts, tree: Path) -> None:
    for record in ports.files.glob(tree, '.test-record*'):
        if is_file(record, ports=ports) and not ports.files.is_link(record):
            ports.files.remove(record)


def remove_request_tree(ports: LandingPorts, team: Team, rec: dict, *, drop: bool = False, force: bool = False,
                        checkpoint: str | None = None) -> None:
    """Keep reviews and findings only when removal succeeds."""
    tree = Path(rec["tree"])
    findings, fails = read_reviews(ports, rec, tree)
    with hold_reviews(ports, team, rec, findings, fails) as states:
        present = ports.files.is_dir(tree)
        if present:
            if not completion_clean(ports, team, rec, tree):
                raise SystemExit(REFUSED)
            _remove_test_records(ports, tree)
        _remove_folder(ports, team, rec, tree, force=force and present, drop=drop, checkpoint=checkpoint)
        if cache_shell(ports, tree) and ports.files.resolve(team.root / "wo") in ports.files.resolve(tree).parents:
            ports.files.remove_tree(tree)
        if ports.files.is_link(tree) or ports.files.exists(tree):
            die(ports, f"{rec['wo']}: {tree} is still there; nothing recorded")
    raise_security_findings(team, rec, findings, states)
