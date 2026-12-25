import errno
import json
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import TypeVar

from dan.landing.checks.claim_proof_folder import OWNER_FILE
from dan.landing.checks.proof_folder_parent import proof_folder_parent
from dan.landing.folders.ting_index import forget_folder
from dan.ports.landing import LandingPorts

T = TypeVar("T")
PREFIXES = ("dan-proof-", "dan-tool-check-", "dan-base-reds-", "dan-zit-")
OWNERLESS_GRACE_SECONDS = 24 * 60 * 60


def _proof_folders(ports: LandingPorts) -> list[Path]:
    parent = proof_folder_parent(ports)
    return [folder for prefix in PREFIXES for folder in ports.files.glob(parent, prefix + "*")
            if ports.files.is_dir(folder)]


def _abandoned(ports: LandingPorts, scratch: Path) -> bool:
    try:
        owner = json.loads(ports.files.read_text(scratch / OWNER_FILE))
    except OSError as error:
        if error.errno == errno.ENOENT:
            return ports.clock.now() - ports.files.info(scratch).mtime > OWNERLESS_GRACE_SECONDS
        raise
    pid = owner["pid"]
    if not ports.proc.pid_alive(pid):
        return True
    recorded, birth = owner["birth"], ports.proc.birth(pid)
    return recorded is not None and birth is not None and recorded != birth


def _attempt(warnings: list[str], step: Callable[..., T], *args: object) -> T | None:
    try:
        return step(*args)
    except Exception as error:
        warnings.append(str(error))
        return None


def sweep_proof_trees(ports: LandingPorts) -> None:
    """Remove each proof folder whose owner is dead, and each one with no owner record past the grace period."""
    warnings: list[str] = []
    for scratch in _attempt(warnings, _proof_folders, ports) or []:
        if _attempt(warnings, _abandoned, ports, scratch):
            _attempt(warnings, forget_folder, ports, scratch / "tree")
            _attempt(warnings, ports.files.remove_tree, scratch)
    if warnings:
        with suppress(Exception):
            detail = " ".join("; ".join(warnings).splitlines())
            ports.emit(f"Proof folder sweep failed: {detail}", file=ports.stderr())
