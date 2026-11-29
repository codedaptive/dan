from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def commit_g4_receipts(folder: Path, zone: str, file_set: dict, cfg: Path) -> str | None:
    """Commit a G4 run's receipts file set on the zone as one receipts-only commit (SPEC-tatertot-stage5 §2 G4 steps
    2-4) and return its commit ID: the folder goes on a new change at zone/<zone>'s tip, the set is replayed there
    (replay_receipts), validation/jin/ alone is committed as `receipts: G4`, and the zone bookmark moves to it. The
    caller holds the zone's ZIT lock. An empty set makes no commit and no jj call, and returns None."""
    if not file_set:
        return None
    jj = host.codeteam_jj
    jj.put_folder_on(folder, f"zone/{zone}", config=cfg)
    host.replay_receipts(folder, file_set)
    jj._jj(["commit", "-m", "receipts: G4", 'root:"validation/jin"'], folder, cfg, None)
    jj._jj(["bookmark", "move", f"zone/{zone}", "--to", "@-"], folder, cfg, None)
    return jj._log(folder, "@-", "commit_id", cfg, None)
