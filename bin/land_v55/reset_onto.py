from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reset_onto(team: Team, folder: Path, origin: str, cfg: Path) -> str:
    """Integration reset in `folder` onto origin (SPEC v5.5 §8 steps 1 and 4); returns its position."""
    return host.codeteam_jj.reset_integration(folder, team.integration, origin, config=cfg)
