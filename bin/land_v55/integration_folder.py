from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def integration_folder(team: Team, cfg: Path) -> Path:
    """The team's integration folder, made on first use: a full jj workspace on the integration bookmark under jj, a
    git worktree on the integration branch under ccwuji. Under ccwuji every call first runs ensure_jj_repo (a no-op
    once its marker is written), so a team switched from jj that still holds its jj integration folder reaches the
    setup that replaces it; under jj it runs only when the folder is missing. Each call also starts an index seed
    (seed_folder, when one is due), without waiting for it."""
    folder = team.root / host.INTEGRATION_FOLDER
    if host.codeteam_jj.history() == "ccwuji" or not folder.exists():
        host.ensure_jj_repo(team, cfg)
    # Checked again: under ccwuji the setup just run may have made the folder.
    if not folder.exists():
        folder.parent.mkdir(parents=True, exist_ok=True)      # jj makes the workspace folder, never its parent
        host.codeteam_jj.add_zone_folder(team.repo, folder, host.INTEGRATION_FOLDER, team.integration, ["."], config=cfg)
        # Q-58, S-11: marks, best effort, the build output that exists now;
        # the hourly sweep marks what builds make later.
        host.codeteam_tm.exclude(host.codeteam_tm.build_dirs(folder))
    # Both callers hold the landing lock: land_under_zit_lock (under cmd_land_change's) and cmd_land_verdict, so the
    # seed is started and never waited for here.
    host.seed_folder(team, folder, wait=False)
    return folder
