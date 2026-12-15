"""A Jin 1 child inherits its parent's queue slot and temporary checkout only in that worktree."""
from pathlib import Path

RUN_ROOT = "CODETEAM_ZONE_RUN_ROOT"


def run_env(root: Path, *, ports) -> dict[str, str]:
    """Mark only the child environment. A later call in the same client is independent."""
    return {**ports.env, RUN_ROOT: str(ports.files.resolve(root))}


def inside_run(root: Path, *, ports) -> bool:
    parent = ports.env.get(RUN_ROOT)
    return bool(parent) and parent == str(ports.files.resolve(root))
