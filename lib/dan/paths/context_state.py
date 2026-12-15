"""Location of the context hook's per-seat record, from the seat's launch environment."""
from pathlib import Path


def context_state_path(worktree, home, manifest, key):
    if worktree:
        return Path(worktree).parent / "ledger" / "ctx-state.json"
    return Path(home) / "run" / "ctx" / f"{Path(manifest).stem}-{key}.json"
