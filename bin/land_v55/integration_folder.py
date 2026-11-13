from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def integration_folder(team: Team, cfg: Path) -> Path:
    """The team's full jj folder on the integration bookmark, made on first use."""
    folder = team.root / host.INTEGRATION_FOLDER
    if not folder.exists():
        host.ensure_jj_repo(team, cfg)
        folder.parent.mkdir(parents=True, exist_ok=True)      # jj makes the workspace folder, never its parent
        host.codeteam_jj.add_zone_folder(team.repo, folder, host.INTEGRATION_FOLDER, team.integration, ["."], config=cfg)
    return folder
