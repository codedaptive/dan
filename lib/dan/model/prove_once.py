from collections.abc import Callable
from pathlib import Path

from dan.model.jin import Proof
from dan.model.prove_work_remains import prove_work_remains


def prove_once(prove: Callable[..., Proof], worktree: Path, **kwargs: object) -> tuple[Proof, str | None]:
    proof = prove(worktree, **kwargs)
    if proof["exit"] == 5:
        proof = prove(worktree, **kwargs)
    return proof, prove_work_remains(str(worktree)) if proof["exit"] == 5 else None
