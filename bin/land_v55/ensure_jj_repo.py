from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ensure_jj_repo(team: Team, cfg: Path) -> None:
    """Set the repository up for the team's history once; a marker marks it done, while the history's state folder
    (.jj, or .git under ccwuji) is still there. The marker is jj-setup.json under jj and ccwuji-setup.json under ccwuji,
    written once setup_repo returns: nothing in land removes jj-setup.json, so a team switched from jj still has it, and
    under ccwuji that file is neither read nor written. Both histories are told whether the team runs ccjin
    (runs_ccjin), which under ccwuji picks the evidence a publish may prove itself with (ccjin-proven, else g7-passed);
    under ccwuji the setup is also given the integration team and each zone's folder paths."""
    history = host.codeteam_jj.history()
    marker = team.dir / ("ccwuji-setup.json" if history == "ccwuji" else "jj-setup.json")
    if marker.exists() and (team.repo / host.codeteam_jj.STATE_FOLDER[history]).is_dir():
        return
    base = team.m.get("base", "main")
    ccjin = host.runs_ccjin(team)
    if history == "ccwuji":
        host.codeteam_jj.setup_repo(team.repo, config=cfg, base=base, integration=team.integration,
                                    zones={zone: host.zone_folder_paths(team, zone) for zone in host.v55_zones(team)},
                                    runs_ccjin=ccjin)
    else:
        host.codeteam_jj.setup_repo(team.repo, config=cfg, base=base, runs_ccjin=ccjin)
    host.save_record(marker, {"time": host.now()})
