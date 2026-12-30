from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.folders.changes import own_work_tree, save_unsaved_diff, uncommitted, uncontained_tip
from dan.landing.folders.clean_folder import CLEAN_FAILED, clean_folder
from dan.landing.folders.detached_line import remove_detached
from dan.landing.folders.gitless_reason import gitless_reason
from dan.landing.folders.guards import require_v55
from dan.landing.folders.identity import resolve_request
from dan.landing.folders.request_worktree import request_worktree
from dan.landing.folders.wrong_branch import WrongBranch
from dan.landing.folders.leftover import leftover
from dan.landing.folders.lock_only import check_dirty_removal
from dan.landing.folders.missing_folder import missing_folder
from dan.landing.folders.plain_remove import plain_remove
from dan.landing.folders.refuse_uncontained import refuse_uncontained
from dan.landing.folders.retire_gone_workspace import retire_gone_workspace
from dan.landing.folders.retirement import mark_removed, retire_request, retired_folder_record
from dan.landing.folders.reviews import hold_reviews, read_reviews
from dan.landing.folders.save_push_checkpoint import HARNESS_FILES, NOT_PUSHED, save_push_checkpoint
from dan.landing.folders.ting_index import forget_folder
from dan.landing.queue.entries import entry_path
from dan.landing.shared.cache import cache_shell
from dan.landing.shared.commands import die, now
from dan.landing.shared.findings import raise_security_findings
from dan.landing.shared.literal_git import literal_git
from dan.landing.shared.make_output import make_output
from dan.model.errors import JjError
from dan.model.process import Result
from dan.paths.sparse import in_sparse
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def cmd_folder_remove(ports: LandingPorts, team, a):
    if a.drop and a.reason is None:
        die(ports, "folder-remove --drop needs a --reason")
    require_v55(ports, "folder-remove", team)
    identity = resolve_request(ports, team, a.wo)
    wo = identity.wo
    rec, retired = retired_folder_record(ports, team, wo)
    if entry_path(team, wo, ports=ports):
        die(ports, f"{wo} is queued: land-cancel it first")
    tree = identity.tree
    registered = identity.registration
    expected = f"refs/heads/req/{identity.zone}/{identity.workspace}"
    if registered and (registered.branch or a.drop) and registered.branch != expected:
        die(ports, f"folder-remove {wo}: {WrongBranch(tree, registered.branch, expected)}")
    if unreadable := gitless_reason(ports, tree):
        retire_gone_workspace(ports, team, rec, retired, unreadable)
        if not ports.files.exists(tree):
            _resolve_cleanup(ports, rec)
        return
    present = ports.files.is_dir(tree)
    if present and not (a.force and a.drop):
        _refuse_changes(ports, team, wo, tree, rec, force=a.force)
    if a.drop:
        rec["drop_reason"] = a.reason
    try:
        refuse_uncontained(ports, team, rec, tree, registered, force=a.force, drop=a.drop)
        drop = a.drop if present else missing_folder(ports, team, rec, tree, force=a.force, drop=a.drop)
        remove_request_tree(ports, team, rec, drop=drop, force=a.force)
    except WrongBranch as e:
        die(ports, f"folder-remove {wo}: {e}")
    except JjError as e:
        die(ports, f"folder-remove {wo}: {e}", 1)
    if retired is None:
        retire_request(ports, team, rec, "folder-remove")
    else:
        mark_removed(ports, rec, retired)
        print(f"removed request folder {wo} ({rec['workspace']}) of retired record {retired.name}")
    _resolve_cleanup(ports, rec)
    if rec.get("clean", {}).get("exit"):
        sys.exit(CLEAN_FAILED)


def _resolve_cleanup(ports: LandingPorts, rec: dict) -> None:
    if "parent" in rec:
        ports.features.cleanup_resolved(rec["wo"], at=now(ports), actor="folder-remove")


def _refuse_changes(ports: LandingPorts, team: Team, wo, tree, rec, *, force: bool):
    """Refuse unchecked or dirty folders unless forced, and unsaved work outside the zone even with force."""
    if not own_work_tree(ports, tree):
        if force:
            return
        die(ports, f"{wo}: cannot check for changes in {tree}; --force removes it")
    dirty = uncommitted(ports, rec, except_records=force)
    if not dirty:
        return
    if force:
        changes = set(dirty.split("\n"))
        for name in HARNESS_FILES:
            path = tree / name
            if not ports.files.is_link(path) and is_file(path, ports=ports):
                changes.discard(f"?? {name}")
        if not changes:
            return
    check_dirty_removal(ports, team, rec, dirty, force=force)


def _save_and_discard(ports: LandingPorts, team: Team, tree: Path, rec: dict) -> Path | None:
    """Remove untracked harness files and save other edits before cleaning the request's paths."""
    history = ports.git_history
    for name in HARNESS_FILES:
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
    tracked = history.status(str(tree), untracked="no")
    held = tuple(p for p in paths if any(in_sparse(path, (p,)) for path in tracked))
    if held:
        literal_git(ports, tree, "restore", "--source=HEAD", "--staged", "--worktree", "--", *held)
    literal_git(ports, tree, "clean", "-fd", "--", *paths)
    return saved


def _print_failed_clean(ports: LandingPorts, rec: dict, cleaned: list[Result], outcome: str) -> None:
    for result in cleaned:
        if result.returncode:
            ports.emit(f"{rec['wo']}: {outcome}; make clean exited {result.returncode}\n{make_output(result)}".rstrip())


@contextmanager
def _kept_on_failure(ports: LandingPorts, rec: dict, cleaned: list[Result]) -> Iterator[None]:
    """Print a failed clean as `<wo>: kept; make clean exited N` when the block raises or dies, then re-raise."""
    try:
        yield
    except (Exception, SystemExit):
        _print_failed_clean(ports, rec, cleaned, "kept")
        raise


def _remove_folder(ports: LandingPorts, team: Team, rec: dict, tree: Path, *, force: bool,
                   drop: bool) -> tuple[str, list[Result]]:
    """Remove the folder by the route that fits it, running `make clean` at most once, in a real directory, just
    before the first call that removes it. Returns the removal outcome and the clean's result, empty when none ran.
    A removal that raises or dies after a failed clean prints that clean first (_kept_on_failure)."""
    cleaned: list[Result] = []

    def clean() -> None:
        if not cleaned and ports.files.is_dir(tree) and not ports.files.is_link(tree):
            cleaned.append(clean_folder(ports, rec, tree))

    forget_folder(ports, tree)
    checked = force and ports.files.is_dir(tree) and own_work_tree(ports, tree)
    saved = _save_and_discard(ports, team, tree, rec) if checked else None
    with _kept_on_failure(ports, rec, cleaned):
        if not drop:
            if (not force or checked) and remove_detached(ports, team, rec, tree, clean):
                return "git worktree remove ran", cleaned
            tip = uncontained_tip(ports.git_history, str(tree), rec["zone"]) if checked else None
            clean()
            if outcome := plain_remove(ports, team, rec, tree, force=force, checked=checked, tip=tip):
                return outcome, cleaned
            _back_up(ports, tree, rec, tip, saved)
        clean()
        ports.history.wuji.remove(team.repo, tree, drop=True)
    return "ccwuji folder remove --drop answered ok", cleaned


def _back_up(ports: LandingPorts, tree: Path, rec: dict, tip: str | None, saved: Path | None) -> None:
    """A failed drop can be retried, but never replace a different backup."""
    history = ports.git_history
    joined = "joined" if "joined" in rec else "never joined"
    reason = f"folder-remove: {rec['wo']} {joined}"
    suffix = f", unsaved work at {saved}" if saved else ""
    if tip is None:
        rec["drop_reason"] = f"{reason}, its work already in zone/{rec['zone']}{suffix}"
        return
    expected_branch = f"refs/heads/req/{rec['zone']}/{rec['workspace']}"
    if history.symbolic_ref(str(tree)) != expected_branch or history.resolve(str(tree)) != tip:
        die(ports, f"{rec['wo']}: request moved during removal, kept {tree}", 1)
    ref = f"refs/backup/folder-remove/{rec['zone']}/{rec['workspace']}"
    prior = history.refs(str(tree), (ref,)).get(ref)
    history.update_ref(str(tree), ref, tip, expected=tip if prior else "")
    ports.emit(f"{rec['wo']}: branch tip saved to {ref}")
    rec["drop_reason"] = f"{reason}, tip kept at {ref}{suffix}"


def remove_request_tree(ports: LandingPorts, team: Team, rec: dict, *, drop: bool = False, force: bool = False) -> None:
    """Remove the request folder rec["tree"], the ccwuji request folder named rec["workspace"]
    on its recorded branch, or with drop, through Wuji's `ccwuji folder remove <tree> --drop`, which removes a folder
    whose branch is not contained in the zone and keeps its tip under refs/wuji/dropped/; a JjError from the removal
    propagates. The security findings and the failed reviews in the folder's guard file are read first
    (security_findings, review_fails); a guard file that cannot be read dies with the folder kept. A joined rec's
    findings are then held for the zone's next publish (hold_security_findings), before the removal, since a joined
    folder's code lands with the zone's next squash; the failed reviews, joined or not, are carried to
    <team.dir>/reviews/<zone>.jsonl (carry_review_fails) for findings-count's G2 count. A removal that raises or dies
    takes both back out. The zone tool's test records (each regular, non-symlink
    root-level `.test-record*` file) are deleted next, when the folder exists; a join does not carry an untracked one
    to the zone (a record the request's history tracks rides in the ccwuji join). A real directory then gets one
    `make clean` (clean_folder), after force has saved unsaved work and after the refusals of a folder with no
    branch, just before the call that removes it; a failed clean does not stop the removal. When the
    removal then raises or dies, the failed clean is printed on stdout, `<wo>: kept; make clean exited N` with make's
    output on the next line, and rec["clean"] stays unset. A folder still
    there after the removal (or made again since, as a test run's cache) that is a real directory inside the
    team's wo/ folder holding only generated entries (cache_shell) is deleted here; any other is kept. If the folder is still there
    afterwards, this exits 5 naming what remains, its git state and the removal outcome. The caller records removal only on
    return. Any earlier rec["clean"] is dropped at the start. Once the folder is gone, rec["clean"] holds the
    exit of the clean that ran, a failed one is printed on stdout, `<wo>: removed; make clean exited N` with
    make's output on the next line, and each finding is raised to the orchestrator (raise_security_findings); an
    unjoined folder was removed without a join, so no publish files its findings: they are raised only."""
    rec.pop("clean", None)
    tree = Path(rec["tree"])
    if save_push_checkpoint(ports, team, rec, "folder-remove", removal=True) == NOT_PUSHED:
        die(ports, f"folder-remove: kept {tree}", NOT_PUSHED)
    if drop:
        request_worktree(ports, team.repo, tree, rec["zone"], rec["workspace"])
    findings, fails = read_reviews(ports, rec, tree)
    with hold_reviews(ports, team, rec, findings, fails) as states:
        if ports.files.is_dir(tree):
            for record in ports.files.glob(tree, '.test-record*'):
                if is_file(record, ports=ports) and not ports.files.is_link(record):
                    ports.files.remove(record)
        reason, cleaned = _remove_folder(ports, team, rec, tree, force=force, drop=drop)
        with _kept_on_failure(ports, rec, cleaned):
            if cache_shell(ports, tree):
                wo = ports.files.resolve(team.root / "wo")
                if wo in ports.files.resolve(tree).parents:
                    ports.files.remove_tree(tree)
                else:
                    reason += f"; outside {wo}"
            if ports.files.is_link(tree) or ports.files.exists(tree):
                die(ports, f"{rec['wo']}: {tree} is still there; nothing recorded. {leftover(ports, team, tree, reason)}")
    for result in cleaned:
        rec["clean"] = {"exit": result.returncode}
    _print_failed_clean(ports, rec, cleaned, "removed")
    raise_security_findings(team, rec, findings, states)
