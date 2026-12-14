from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# fold's exit when the fold stands but the zone folder sync after its join failed, as join's exit 4.
SYNC_FAILED = 4


def cmd_fold(team, a):
    """Fold Kong's fix request a.fix into zone a.zone's squash that is out (SPEC v5.5 §11 "Kong's fold", §7 step 3):
    the fix folder joins the zone (once more when the join answers "moved" without conflicts), codeteam_jj.fold_fix
    remakes the squash from what it carried plus the fix, keeping its change ID, and the fix folder is removed, its
    failed reviews carried to <team.dir>/reviews/<zone>.jsonl first (review_fails, carry_review_fails). The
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
    host.require_v55("fold", team)
    zone, fix = a.zone, a.fix
    what = f"fold {zone} --fix {fix}"
    if zone not in host.v55_zones(team):
        host.die(f"fold {zone}: not a zone of this team")
    key = f"zone/{zone}"
    held = {"lock": lambda _path: host.nullcontext()}
    with host.codeteam_jj.zit_lock(team.repo, key):
        with host.landing_hold_lock(team, zone), host.jj_failures(what):
            if zone in host.held_zones(team):
                host.die(f"{what}: a running landing holds the zone's squash; fold once the landing ends", host.GATE)
            before = host.zone_squash_commit(team, zone)
            approved = (host.standing_approval(team, zone, before) or {}).get("commit_id")
            void = None if approved else (host.approval_record(team, zone, before) or {}).get("commit_id")
            folder = _fix_folder(team, zone, fix, what)
            fails = host.review_fails(host.Path(folder))
            try:
                result = _join_fix(team, folder, fix, key, held, what)
                squash, _zone_move = host.codeteam_jj.fold_fix(team.repo, key, fix, **held)
            except host.codeteam_jj.JjError as e:
                host.exit_on_paused(what, e)
                raise
            host.carry_fixes(team, before, squash.commit_id)
            with host.carry_review_fails(team, {"zone": zone, "wo": fix}, fails):
                host.codeteam_jj.remove_folder(team.repo, fix)
        if void:
            _void(team, key, what, void, squash, "was made from a commit before it, or of unshown order")
        else:
            _rerecord(team, zone, key, what, approved, squash)
    print(f"fold {zone} {squash.change_id} {squash.commit_id}")
    if warning := getattr(result, "warning", None):
        detail = "; ".join(line.strip() for line in warning.splitlines() if line.strip())
        print(f"{what}: zone folder sync failed: {detail}", file=host.sys.stderr)
        host.sys.exit(SYNC_FAILED)


def _join_fix(team: Team, folder: str, fix: str, key: str, held: dict, what: str):
    """Retry a clean move once and require the zone to take the fix before folding."""
    zone_before = host.git(folder, "rev-parse", key).stdout.strip()
    record = team.wo_file(fix)
    base = host.json.loads(record.read_text()).get("base") if record.exists() else None
    for _ in range(2):
        tip = host.git(folder, "rev-parse", "HEAD").stdout.strip()
        result = host.codeteam_jj.join(team.repo, folder, fix, key, **held, **host.join_base(base))
        if result.status != "moved" or result.conflicts:
            break
    if host.not_joined(result, folder, key, zone_before, tip):
        print(f"{what}: not-joined {key} stayed at {zone_before}; tip {tip}; kept folder {folder}")
        host.sys.exit(1)
    if result.status != "joined":
        _not_joined(what, key, result)
    return result


def _fix_folder(team: Team, zone: str, fix: str, what: str) -> str:
    """The fix folder's path, once it is found among the zone's open request folders and holds no unsaved changes;
    else exit 5, naming it. Other open request folders of the zone do not stop the fold."""
    folder = _request_folders(team, zone).get(fix)
    if folder is None:
        host.die(f"{what}: no fix folder on refs/heads/req/{zone}/{fix}")
    if dirty := host.git(folder, "status", "--porcelain").stdout.strip():
        host.die(f"{what}: unsaved changes in {folder}; save them (ccwuji save) first\n{dirty[:800]}")
    return folder


def _rerecord(team: Team, zone: str, key: str, what: str, approved: str | None, squash) -> None:
    """Move the approval from approved to the folded squash's commit when kept_approval keeps it (unchanged, or only
    Kong's recorded fix since approved), through rerecord_if_approved, so an approval dropped meanwhile stays dropped; else
    print that it is void and send Kong a REQUEST to review the squash again. A library failure in that check counts as
    void, as in keep_moved_approval, since the fold already stands. With no approval, nothing."""
    if approved is None:
        return
    try:
        kept = host.kept_approval(team, zone, approved, squash.commit_id)
    except host.codeteam_jj.JjError:
        kept = None
    if kept is not None:
        host.rerecord_if_approved(team, zone, approved, lambda: host.save_kept_approval(
            team, zone, squash.change_id, squash.commit_id, kept, approved))
        return
    _void(team, key, what, approved, squash, "carried more than the recorded fix")


def _void(team: Team, key: str, what: str, approved: str, squash, why: str) -> None:
    """Print that the approval at approved is void for the folded squash, and why (the fold carried more than the
    recorded fix, or the squash it folded was made before the approval), and send Kong a REQUEST to review it again."""
    print(f"{what}: the approval at {approved} is void: the folded squash {why}; Kong reviews it again")
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST",
                f"{squash.change_id} of {key} was folded and its approval at {approved} is void ({why}); review it: "
                f"show {squash.change_id} --since-approval")


def _request_folders(team: Team, zone: str) -> dict[str, str]:
    """Each open request folder of the zone by its request name: the worktrees on refs/heads/req/<zone>/<name>."""
    prefix, folders, tree = f"branch refs/heads/req/{zone}/", {}, None
    for line in host.git(team.repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            tree = line.removeprefix("worktree ")
        elif line.startswith(prefix) and tree is not None:
            folders[line.removeprefix(prefix)] = tree
    return folders


def _not_joined(what: str, zone: str, result) -> None:
    """Exit 2 naming each conflicted commit and its files, or 3 when the zone moved again on the second join."""
    if result.status == "moved" and not result.conflicts:
        host.die(f"{what}: {zone} moved again during the fold; fold again", host.GATE)
    print(f"{what}: the fix conflicts with {zone}; resolve it in the fix folder, save, and fold again")
    for commit, paths in result.conflicts.items():
        print(f"  {commit} {', '.join(paths)}")
    host.sys.exit(host.CONFLICT)
