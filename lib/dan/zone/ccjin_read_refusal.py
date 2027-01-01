"""Why Jin's proven records cannot answer for a worktree: ccjin proven accepts no comparison base."""
from pathlib import Path

from dan.model.errors import GitError
from dan.zone.jin_proof_base import jin_proof_base
from dan.zone.ports import Ports


def ccjin_read_refusal(root: Path, *, ports: Ports) -> str | None:
    try:
        base = jin_proof_base(root, ports=ports)
    except (GitError, OSError, ValueError) as error:
        return f"ccjin comparison base unavailable: {error}"
    if base is None:
        return None
    return f"ccjin proven cannot answer: it accepts no comparison base, and this worktree is compared with {base}"
