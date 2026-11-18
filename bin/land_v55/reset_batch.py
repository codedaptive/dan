from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reset_batch(team: Team, rec: dict, folder: Path, cfg: Path, origin: str | None = None,
                step: str = "land-verdict") -> str:
    """Integration back on the base a landing started from (or `origin`), LANDING_FILE removed and the position
    recorded under `step`; returns that position. One landing: reset_landing. A batch: reset_integration onto each
    landed member's predecessor, newest first, so each call abandons the merge on integration's tip (it abandons only
    `integration & merges() ~ ::origin`, never a merge below the origin it is given), then reset_landing for the last
    step, which abandons the first member's merge."""
    if "batch" in rec:
        positions = [member["position"] for member in rec["batch"]]
        for previous in reversed(positions[:-1]):
            host.codeteam_jj.reset_integration(folder, team.integration, previous, config=cfg)
    return host.reset_landing(team, rec, folder, cfg, origin, step)
