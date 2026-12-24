import errno
import json
from contextlib import suppress
from pathlib import Path

from dan.landing.checks.claim_proof_folder import OWNER_FILE
from dan.landing.checks.drop_proof_tree import drop_proof_tree
from dan.ports.landing import LandingPorts


def _live_owner(ports: LandingPorts, scratch: Path) -> bool:
    try:
        owner = json.loads(ports.files.read_text(scratch / OWNER_FILE))
    except OSError as error:
        if error.errno == errno.ENOENT:
            return False
        raise
    pid = owner["pid"]
    if not ports.proc.pid_alive(pid):
        return False
    recorded, birth = owner["birth"], ports.proc.birth(pid)
    return recorded is None or birth is None or recorded == birth


def sweep_proof_trees(ports: LandingPorts, repo: str) -> None:
    warnings = []
    try:
        for worktree in ports.git_history.worktrees(repo):
            try:
                tree = Path(worktree.path)
                if tree == Path(repo) or not tree.match("dan-proof-*/tree"):
                    continue
                if not _live_owner(ports, tree.parent):
                    drop_proof_tree(ports, repo, tree.parent, ports.files.remove_tree)
            except Exception as error:
                warnings.append(str(error))
    except Exception as error:
        warnings.append(str(error))
    if warnings:
        with suppress(Exception):
            detail = " ".join("; ".join(warnings).splitlines())
            ports.emit(f"Proof worktree sweep failed: {detail}", file=ports.stderr())
