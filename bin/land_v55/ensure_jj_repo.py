from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ensure_jj_repo(team: Team, cfg: Path) -> None:
    """Make the repository a colocated jj repository once; jj-setup.json marks it done, while .jj is still there."""
    marker = team.dir / "jj-setup.json"
    if marker.exists() and (team.repo / ".jj").is_dir():
        return
    host.codeteam_jj.setup_repo(team.repo, config=cfg, base=team.m.get("base", "main"))
    host.save_record(marker, {"time": host.now()})
