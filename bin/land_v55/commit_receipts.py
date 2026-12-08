from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def commit_receipts(folder: Path, bookmark: str, gate: str, file_set: dict, cfg: Path) -> str | None:
    """Commit a receipts file set on bookmark as one receipts-only commit (SPEC-tatertot-stage5 §2 G4 steps 2-4, G7)
    and return its commit ID; G4 commits on zone/<zone>, G7 on integration. The set's paths in the folder's @ are
    first put back to @'s parent, so the change the folder leaves holds no receipt: left empty, `jj new` abandons it,
    and any other path it changed stays there, out of the commit. Then the folder goes on a new change at bookmark,
    the set is replayed there (replay_receipts), validation/jin/ alone is committed as `receipts: <gate>`, and the
    bookmark moves to it. Under history "ccwuji" the set is replayed in the folder as it stands and its paths are
    committed as `receipts: <gate>` through commit_files (`ccwuji commit-files`, SPEC-cli 06), with no jj call:
    ccwuji commits on the folder's own zone, or on integration inside a landing, so bookmark is not read. The caller
    holds the lock its gate runs under (G4 the zone's ZIT lock, G7 the landing lock). An empty set makes no commit
    and no jj or ccwuji call, and returns None."""
    if not file_set:
        return None
    jj = host.codeteam_jj
    if jj.history() == "ccwuji":
        host.replay_receipts(folder, file_set)
        return jj.commit_files(folder, list(file_set), f"receipts: {gate}", config=cfg)
    # root-file: names one exact path from the folder's root; json.dumps quotes it as a jj string literal.
    jj._jj(["restore", "--", *(f"root-file:{host.json.dumps(path)}" for path in file_set)], folder, cfg, None)
    jj.put_folder_on(folder, bookmark, config=cfg)
    host.replay_receipts(folder, file_set)
    jj._jj(["commit", "-m", f"receipts: {gate}", 'root:"validation/jin"'], folder, cfg, None)
    jj._jj(["bookmark", "move", bookmark, "--to", "@-"], folder, cfg, None)
    return jj._log(folder, "@-", "commit_id", cfg, None)
