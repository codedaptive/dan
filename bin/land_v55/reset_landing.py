from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reset_landing(team: Team, rec: dict, folder: Path, cfg: Path, origin: str | None = None,
                  step: str = "land-verdict") -> str:
    """First the placeless failures rec carries in "g7_placeless" move to OWED_FILE (off_path_fix_forward, owe_only),
    so a raise after the landing stops waiting leaves them owed. Then integration is reset onto the visible commit of
    `origin`'s change when given, else of the base the landing started from (rec["base"]) (reset_onto: a recorded
    commit hidden by a rewrite since is never revived); its position is recorded (S-1) under `step`, the command that
    reset it; the landing no longer waits, and the position is returned."""
    host.off_path_fix_forward(team, rec, [], owe_only=True)
    position = host.reset_onto(team, folder, rec["base"] if origin is None else origin, cfg)
    host.record_positions(team, {f"refs/heads/{team.integration}": position}, step)
    (team.dir / host.LANDING_FILE).unlink()
    return position
