from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def integration_folder(team: Team, cfg: Path) -> Path:
    """The team's integration folder, made on first use: a git worktree on the integration branch. Every call first
    runs ensure_ccwuji_repo (a no-op once its marker is written). Each call also starts an index seed (seed_folder, when
    one is due), without waiting for it."""
    folder = team.root / host.INTEGRATION_FOLDER
    host.ensure_ccwuji_repo(team, cfg)
    if not folder.exists():
        folder.parent.mkdir(parents=True, exist_ok=True)      # add_zone_folder makes the folder, never its parent
        host.codeteam_jj.add_zone_folder(team.repo, folder, host.INTEGRATION_FOLDER, team.integration, ["."], config=cfg)
        # Q-58, S-11: marks, best effort, the build output that exists now;
        # the hourly sweep marks what builds make later.
        host.codeteam_tm.exclude(host.codeteam_tm.build_dirs(folder))
    # All three callers hold the landing lock: land_under_zit_lock (under cmd_land_change's), cmd_land_verdict and
    # cmd_back_out, so the seed is started and never waited for here.
    host.seed_folder(team, folder, wait=False)
    return folder
