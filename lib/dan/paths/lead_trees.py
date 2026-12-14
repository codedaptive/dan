"""The session ledger's ordered search for a worktree named by a lead token."""
from pathlib import Path


def lead_trees(raw: str, lane_dir: Path, wo_root: Path | None, repo: Path | str | None):
    name = raw if raw.startswith("agent-") or "/" in raw else f"agent-{raw}"
    yield Path(name)
    yield lane_dir / "requests" / name
    if wo_root is not None and "/" not in raw:
        yield wo_root / raw
        yield wo_root / name
    if repo is not None:
        yield Path(repo) / ".claude" / "worktrees" / name
