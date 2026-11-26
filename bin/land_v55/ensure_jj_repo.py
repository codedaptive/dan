from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ensure_jj_repo(team: Team, cfg: Path) -> None:
    """Set the repository up for the team's history once; jj-setup.json marks it done, while the history's state
    folder (.jj, or .git under mr) is still there. Under mr the setup is also given the integration team and each
    zone's folder paths."""
    marker = team.dir / "jj-setup.json"
    history = host.codeteam_jj.history()
    if marker.exists() and (team.repo / host.codeteam_jj.STATE_FOLDER[history]).is_dir():
        return
    base = team.m.get("base", "main")
    if history == "mr":
        host.codeteam_jj.setup_repo(team.repo, config=cfg, base=base, integration=team.integration,
                                    zones={zone: host.zone_folder_paths(team, zone) for zone in host.v55_zones(team)})
    else:
        host.codeteam_jj.setup_repo(team.repo, config=cfg, base=base)
    host.save_record(marker, {"time": host.now()})
