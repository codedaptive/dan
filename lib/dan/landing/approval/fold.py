from __future__ import annotations

import json
from contextlib import nullcontext
from pathlib import Path

import dan.landing.approval.squash as approval_squash
import dan.landing.approval.verify as approval_verify
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.partners as folders_partners
import dan.landing.landing.integration as landing_integration
import dan.landing.moves.locks as moves_locks
import dan.landing.moves.records as moves_records
import dan.landing.moves.save as moves_save
from dan.landing.approval.records import approval_record
from dan.landing.approval.retention import kept_approval, save_kept_approval
from dan.landing.checks.proof import gate
from dan.landing.folders.changes import uncontained_tip
from dan.landing.folders.completion_clean import completion_clean
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.remote_push import push_to_remote
from dan.landing.folders.reviews import carry_review_fails, review_fails
from dan.landing.review.fixes import carry_fixes
from dan.landing.shared.commands import CONFLICT, GATE, die, git
from dan.manifest.landing import jin2
from dan.model.errors import GitError, JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

SYNC_FAILED = 4


def cmd_fold(ports: LandingPorts, team, a):
    """Fold Kong's fix request a.fix into zone a.zone's squash that is out (SPEC v5.5 §11 "Kong's fold", §7 step 3):
    the fix folder joins the zone (once more when the join answers "moved" without conflicts), codeteam_jj.fold_fix
    remakes the squash from what it carried plus the fix, keeping its change ID, and the fix folder is removed, its
    failed reviews carried to <team.dir>/reviews/<zone>.jsonl first (review_fails, carry_review_fails). A
    failed completion_clean keeps the fix folder, and the fold carries on. The
    squash's approval, read before the fold, is then re-recorded at the folded commit (_rerecord); the approval carried
    is the one standing at the pre-fold commit (standing_approval): a record naming it, or one it was made at or after;
    none when it was made before the approval, and then a record the zone holds is void: printed, and Kong is sent a
    REQUEST to review the squash again (_void), with nothing re-recorded. Prints
    `fold <zone> <change_id> <commit_id>` last.

    Exit 5 for a zone this team does not know. The rest runs under the zone's ZIT lock, and the fold under its landing
    hold as well, taken in that order, so no folder opened before the lock is missed: exit 3 while a running landing
    holds the zone; exit 5 when there is no fix folder (a worktree on refs/heads/req/<zone>/<fix>), or, naming the
    folder, when it holds unsaved changes; exit 2 when the join conflicts, naming each conflicted commit's files;
    exit 3 when the zone moved again on the second join; exit 2 when ccwuji refuses the join or the fold because the
    zone stays paused (exit_on_paused; fold_fix settles a receipt-only pause, the join none), naming its folder (and
    files, as status reads them). When the join stands but its zone folder sync failed, the fold still folds, removes
    the folder and re-records, then prints the sync error on one stderr line and exits 4. A library refusal exits 1
    (jj_failures), as does a not-joined fix, whose folder is kept without folding."""
    require_landing(ports, "fold", team)
    zone, fix = a.zone, a.fix
    what = f"fold {zone} --fix {fix}"
    if zone not in folders_coordinators.v55_zones(team):
        die(ports, f"fold {zone}: not a zone of this team")
    key = f"zone/{zone}"
    held = {"lock": lambda _path: nullcontext()}
    with ports.history.zit_lock(team.repo, key):
        with moves_locks.landing_hold_lock(ports, team, zone), jj_failures(ports, what):
            if zone in moves_records.held_zones(ports, team):
                die(ports, f"{what}: a running landing holds the zone's squash; fold once the landing ends", GATE)
            before = landing_integration.zone_squash_commit(ports, team, zone)
            approved = (approval_verify.standing_approval(ports, team, zone, before) or {}).get("commit_id")
            void = None if approved else (approval_record(ports, team, zone, before) or {}).get("commit_id")
            folder = _fix_folder(ports, team, zone, fix, what)
            fails = review_fails(ports, Path(folder))
            try:
                result = _join_fix(ports, team, folder, fix, key, held, what)
                squash, _zone_move = ports.history.fold_fix(team.repo, key, fix, **held)
            except JjError as e:
                approval_squash.exit_on_paused(ports, what, e)
                raise
            carry_fixes(ports, team, before, squash.commit_id)
            _dispose_fix_folder(ports, team, zone, fix, Path(folder), fails)
        if void:
            _void(ports, team, key, what, void, squash, "was made from a commit before it, or of unshown order")
        else:
            _rerecord(ports, team, zone, key, what, approved, squash)
    ports.emit(f"fold {zone} {squash.change_id} {squash.commit_id}")
    if warning := getattr(result, "warning", None):
        detail = "; ".join(line.strip() for line in warning.splitlines() if line.strip())
        ports.emit(f"{what}: zone folder sync failed: {detail}", file=ports.stderr())
        raise SystemExit(SYNC_FAILED)


def _join_fix(ports: LandingPorts, team: Team, folder: str, fix: str, key: str, held: dict, what: str):
    """Retry a clean move once and require the zone to take the fix before folding."""
    zone_before = git(ports, folder, "rev-parse", key).stdout.strip()
    record = team.wo_file(fix)
    base = json.loads(ports.files.read_text(record)).get("base") if ports.files.exists(record) else None

    def require_fix_proof():
        if jin2(team.m) and gate(ports, team, Path(folder), level="zut", base=zone_before)["exit"]:
            die(ports, f"{what}: Jin did not prove {fix}", GATE)

    require_fix_proof()
    for _ in range(2):
        tip = git(ports, folder, "rev-parse", "HEAD").stdout.strip()
        result = ports.history.join(team.repo, folder, fix, key, **held, **folders_partners.join_base(ports, base))
        if result.status != "moved" or result.conflicts:
            break
        if jin2(team.m):
            zone_before = git(ports, folder, "rev-parse", key).stdout.strip()
            require_fix_proof()
    if folders_partners.not_joined(ports, result, folder, key, zone_before, tip):
        ports.emit(f"{what}: not-joined {key} stayed at {zone_before}; tip {tip}; kept folder {folder}")
        raise SystemExit(1)
    if result.status != "joined":
        _not_joined(ports, what, key, result)
    return result


def _fix_folder(ports: LandingPorts, team: Team, zone: str, fix: str, what: str) -> str:
    """The fix folder's path, once it is found among the zone's open request folders and holds no unsaved changes;
    else exit 5, naming it. Other open request folders of the zone do not stop the fold."""
    folder = _request_folders(ports, team, zone).get(fix)
    if folder is None:
        die(ports, f"{what}: no fix folder on refs/heads/req/{zone}/{fix}")
    if dirty := git(ports, folder, "status", "--porcelain").stdout.strip():
        die(ports, f"{what}: unsaved changes in {folder}; save them (ccwuji save) first\n{dirty[:800]}")
    return folder


def _dispose_fix_folder(ports: LandingPorts, team: Team, zone: str, fix: str, folder: Path, fails: list[dict]) -> None:
    """Remove the folded fix's folder and carry its failed reviews only after clean and remote preservation."""
    rec = team.wo(fix) if ports.files.exists(team.wo_file(fix)) else {"wo": fix}
    if not completion_clean(ports, team, rec, folder):
        return
    try:
        tip = uncontained_tip(ports.git_history, str(folder), zone, team.c("zone_remote", None))
        if tip:
            push_to_remote(ports, team, zone, tip, to_zone=False)
    except GitError as error:
        ports.emit(kept_line(fix, "; ".join(str(error).splitlines())), file=ports.stderr())
        return
    with carry_review_fails(ports, team, {"zone": zone, "wo": fix}, fails):
        ports.history.remove_folder(team.repo, fix)


def _rerecord(ports: LandingPorts, team: Team, zone: str, key: str, what: str, approved: str | None, squash) -> None:
    """Move the approval from approved to the folded squash's commit when kept_approval keeps it (unchanged, or only
    Kong's recorded fix since approved), through rerecord_if_approved, so an approval dropped meanwhile stays dropped; else
    print that it is void and send Kong a REQUEST to review the squash again. A library failure in that check counts as
    void, as in keep_moved_approval, since the fold already stands. With no approval, nothing."""
    if approved is None:
        return
    try:
        kept = kept_approval(ports, team, zone, approved, squash.commit_id)
    except JjError:
        kept = None
    if kept is not None:
        moves_save.rerecord_if_approved(
            ports,
            team,
            zone,
            approved,
            lambda: save_kept_approval(ports, team, zone, squash.change_id, squash.commit_id, kept, approved),
        )
        return
    _void(ports, team, key, what, approved, squash, "carried more than the recorded fix")


def _void(ports: LandingPorts, team: Team, key: str, what: str, approved: str, squash, why: str) -> None:
    """Print that the approval at approved is void for the folded squash, and why (the fold carried more than the
    recorded fix, or the squash it folded was made before the approval), and send Kong a REQUEST to review it again."""
    ports.emit(f"{what}: the approval at {approved} is void: the folded squash {why}; Kong reviews it again")
    team.notify(
        team.c("kong", team.m.get("guard", "Kong")),
        "REQUEST",
        f"{squash.change_id} of {key} was folded and its approval at {approved} is void ({why}); review it: "
        f"show {squash.change_id} --since-approval",
    )


def _request_folders(ports: LandingPorts, team: Team, zone: str) -> dict[str, str]:
    """Each open request folder of the zone by its request name: the worktrees on refs/heads/req/<zone>/<name>."""
    prefix, folders, tree = f"branch refs/heads/req/{zone}/", {}, None
    for line in git(ports, team.repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            tree = line.removeprefix("worktree ")
        elif line.startswith(prefix) and tree is not None:
            folders[line.removeprefix(prefix)] = tree
    return folders


def _not_joined(ports: LandingPorts, what: str, zone: str, result) -> None:
    """Exit 2 naming each conflicted commit and its files, or 3 when the zone moved again on the second join."""
    if result.status == "moved" and not result.conflicts:
        die(ports, f"{what}: {zone} moved again during the fold; fold again", GATE)
    ports.emit(f"{what}: the fix conflicts with {zone}; resolve it in the fix folder, save, and fold again")
    for commit, paths in result.conflicts.items():
        ports.emit(f"  {commit} {', '.join(paths)}")
    raise SystemExit(CONFLICT)
