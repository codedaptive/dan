from pathlib import Path

from dan.zone.refused_text import refused_text


def cargo_outside_worktree(target: str, crate: Path, base: Path) -> str:
    return refused_text(f"{target} resolves to {crate}, outside the worktree {base}, so test-one runs no test for it.")
