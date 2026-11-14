from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reset_landing(team: Team, rec: dict, folder: Path, cfg: Path, origin: str | None = None,
                  step: str = "land-verdict") -> str:
    """Integration reset to `origin` when given, else to the base the landing started from (rec["base"]); its position
    is recorded (S-1) under `step`, the command that reset it; the landing no longer waits, and the position is
    returned."""
    position = host.codeteam_jj.reset_integration(folder, team.integration, rec["base"] if origin is None else origin,
                                                  config=cfg)
    host.record_positions(team, {f"refs/heads/{team.integration}": position}, step)
    (team.dir / host.LANDING_FILE).unlink()
    return position
