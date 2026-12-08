from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccwuji_folders(team: Team, cfg: Path) -> None:
    """Replace the team's jj folders with ccwuji ones (SPEC v5.5 §11 step 4, folders): each zone's zwt/<zone> and the
    integration folder that has a `.jj` at its top is removed, and git's worktree registrations are then pruned (best
    effort: a failed prune does not stop the setup); then each removed zone folder is made again by
    ensure_zone_folder (ccwuji folder zone, root_links, prepare, seed) and a removed integration folder as a git
    worktree on the integration branch. Request folders are not in the set: the drain (§11 step 2) leaves none open
    before the move. A folder with no `.jj` (a ccwuji folder, or none) is left alone, and a zone never cut is made on
    first use, as before.

    Every folder is checked for an unsaved edit (`jj diff -r @` lists a path) before any is removed, so a JjError
    naming the folder stops the setup with nothing removed. The checks and removals hold the folder lock
    ensure_zone_folder takes; the folders are made after it is released, since that flock is not re-entrant.
    Re-entry: ensure_jj_repo's marker skips this step once written; a run stopped after some removals leaves those
    folders absent, and ensure_zone_folder and integration_folder make them on next use."""
    jj = host.codeteam_jj
    zones = [zone for zone in host.v55_zones(team) if (team.root / "zwt" / zone / ".jj").is_dir()]
    integration = team.root / host.INTEGRATION_FOLDER
    folders = [team.root / "zwt" / zone for zone in zones] + ([integration] if (integration / ".jj").is_dir() else [])
    with jj._exclusive(host.folder_lock_path(team)):
        for folder in folders:
            if jj._jj(["diff", "-r", "@", "--name-only"], folder, cfg, None).stdout.strip():
                raise jj.JjError(f"ccwuji_folders: {folder} has unsaved edits")
        for folder in folders:
            jj.drop_jj_folder(team.repo, folder, config=cfg)
        # A removed jj folder that was also a git worktree stays registered in git, and `ccwuji folder zone` then
        # fails on that path; prune drops the registrations whose folders are gone. Best effort: its code is ignored.
        host.git(team.repo, "worktree", "prune", check=False)
    for zone in zones:
        host.ensure_zone_folder(team, zone, cfg)
    if integration in folders:
        jj.add_zone_folder(team.repo, integration, host.INTEGRATION_FOLDER, team.integration, ["."], config=cfg)
        host.codeteam_tm.exclude(host.codeteam_tm.build_dirs(integration))
