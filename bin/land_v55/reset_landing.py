from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reset_landing(team: Team, rec: dict, folder: Path, cfg: Path) -> str:
    """Integration back on the base the landing started from, recorded (S-1); the landing no longer waits."""
    position = host.codeteam_jj.reset_integration(folder, team.integration, rec["base"], config=cfg)
    host.record_positions(team, {f"refs/heads/{team.integration}": position}, "land-verdict")
    (team.dir / host.LANDING_FILE).unlink()
    return position
