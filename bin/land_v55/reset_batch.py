from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reset_batch(team: Team, rec: dict, folder: Path, cfg: Path, origin: str | None = None,
                step: str = "land-verdict") -> str:
    """Integration back on the base a landing started from (or `origin`), LANDING_FILE removed and the position
    recorded under `step`; returns that position. One landing, or a batch under history "ccwuji": reset_landing, once;
    `ccwuji back-out` takes the whole batch off and lands only on its origin, never between members (SPEC v5.5 §11,
    To the base). A batch under jj: reset_onto each landed member's predecessor, newest first, so each call abandons
    the merge on integration's tip (it abandons only `integration & merges() ~ ::origin`, never a merge below the
    origin it is given), then reset_landing for the last step, which abandons the first member's merge."""
    if "batch" in rec and host.codeteam_jj.history() != "ccwuji":
        positions = [member["position"] for member in rec["batch"]]
        for previous in reversed(positions[:-1]):
            host.reset_onto(team, folder, previous, cfg)
    return host.reset_landing(team, rec, folder, cfg, origin, step)
