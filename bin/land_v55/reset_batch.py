from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reset_batch(team: Team, rec: dict, folder: Path, cfg: Path, origin: str | None = None,
                step: str = "land-verdict") -> str:
    """Integration back on the base a landing started from (or `origin`), rec's "g7_placeless" owed in OWED_FILE first,
    LANDING_FILE removed and the position recorded under `step`; returns that position. One landing or a batch:
    reset_landing, once; `ccwuji back-out` takes the whole batch off and lands only on its origin, never between members (SPEC v5.5 §11, To the base)."""
    return host.reset_landing(team, rec, folder, cfg, origin, step)
