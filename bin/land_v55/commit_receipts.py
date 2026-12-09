from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def commit_receipts(folder: Path, gate: str, file_set: dict, cfg: Path) -> str | None:
    """Commit a receipts file set as one receipts-only commit (SPEC-tatertot-stage5 §2 G4 steps 2-4, G7) and return
    its commit ID; G4 commits on zone/<zone>, G7 on integration. The set is replayed in the folder as it stands
    (replay_receipts) and its paths are committed as `receipts: <gate>` through commit_files (`ccwuji commit-files`,
    SPEC-cli 06): ccwuji commits on the folder's own zone, or on integration inside a landing. The caller holds the lock its gate runs under (G4 the zone's ZIT lock, G7 the landing lock). An empty set
    makes no commit and no ccwuji call, and returns None."""
    if not file_set:
        return None
    host.replay_receipts(folder, file_set)
    return host.codeteam_jj.commit_files(folder, list(file_set), f"receipts: {gate}", config=cfg)
