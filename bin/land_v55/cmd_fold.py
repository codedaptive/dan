from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# fold's exit when the fold stands but the zone folder sync after its join failed, as join's exit 4.
SYNC_FAILED = 4


def cmd_fold(team, a):
    """Fold Kong's fix request a.fix into zone a.zone's squash that is out (SPEC v5.5 §11 "Kong's fold", §7 step 3):
    the fix folder joins the zone (once more when the join answers "moved" without conflicts), codeteam_jj.fold_fix
    remakes the squash from what it carried plus the fix, keeping its change ID, and the fix folder is removed. Prints
    `fold <zone> <change_id> <commit_id>`.

    Exit 5 for a zone this team does not know. The rest runs under the zone's ZIT lock and its landing hold, taken in
    that order, so no folder opened before the lock is missed: exit 3 while a running landing holds the zone; exit 5
    when there is no fix folder (a worktree on refs/heads/req/<zone>/<fix>), or, naming the folder, when it holds
    unsaved changes; exit 3 while another request folder of the zone is open (named); exit 2 when the join conflicts,
    naming each conflicted commit's files; exit 3 when the zone moved again on the second join. When the join stands
    but its zone folder sync failed, the fold still folds and removes the folder, then prints the sync error on one
    stderr line and exits 4. A library refusal exits 1 (jj_failures)."""
    host.require_v55("fold", team)
    zone, fix = a.zone, a.fix
    what = f"fold {zone} --fix {fix}"
    if zone not in host.v55_zones(team):
        host.die(f"fold {zone}: not a zone of this team")
    key = f"zone/{zone}"
    # The ZIT lock is held here and is not re-entrant, so the seams are told not to take it again.
    held = {"lock": lambda _path: host.nullcontext()}
    with (host.codeteam_jj.zit_lock(team.repo, key), host.landing_hold_lock(team, zone), host.jj_failures(what)):
        if zone in host.held_zones(team):
            host.die(f"{what}: a running landing holds the zone's squash; fold once the landing ends", host.GATE)
        folder = _fix_folder(team, zone, fix, what)
        result = host.codeteam_jj.join(team.repo, folder, fix, key, **held)
        if result.status == "moved" and not result.conflicts:
            result = host.codeteam_jj.join(team.repo, folder, fix, key, **held)
        if result.status != "joined":
            _not_joined(what, key, result)
        # The zone's move (fold_fix's second value) is not used: the squash's change ID and commit are the answer.
        squash, _zone_move = host.codeteam_jj.fold_fix(team.repo, key, fix, **held)
        host.codeteam_jj.remove_folder(team.repo, fix)
    print(f"fold {zone} {squash.change_id} {squash.commit_id}")
    if warning := getattr(result, "warning", None):
        detail = "; ".join(line.strip() for line in warning.splitlines() if line.strip())
        print(f"{what}: zone folder sync failed: {detail}", file=host.sys.stderr)
        host.sys.exit(SYNC_FAILED)


def _fix_folder(team: Team, zone: str, fix: str, what: str) -> str:
    """The fix folder's path, once it is found, holds no unsaved changes and is the zone's only open request folder;
    else exit 5 (missing or unsaved) or 3 (others open), naming them."""
    folders = _request_folders(team, zone)
    folder = folders.pop(fix, None)
    if folder is None:
        host.die(f"{what}: no fix folder on refs/heads/req/{zone}/{fix}")
    if dirty := host.git(folder, "status", "--porcelain").stdout.strip():
        host.die(f"{what}: unsaved changes in {folder}; save them (ccwuji save) first\n{dirty[:800]}")
    if folders:
        host.die(f"{what}: other request folders of {zone} are open: {', '.join(sorted(folders))}; fold once they "
                 "are joined or removed", host.GATE)
    return folder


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
