"""check_key: what a recorded cctao pass depends on besides the tree, for tool-check's reuse."""

from __future__ import annotations

import hashlib
from pathlib import Path

from dan.ports.landing import LandingPorts


def check_key(ports: LandingPorts, top: Path, rules: str) -> dict:
    """{"rules_hash": sha256 hex of the rules file at top / rules (an absolute rules stays absolute), None when it
    cannot be read; "cctao_version": the stripped stdout of `codeteam-slot cctao --version` run at top, None when
    codeteam-slot is not found, the run cannot start or it exits non-zero}."""
    try:
        rules_hash = hashlib.sha256(ports.files.read_bytes(top / rules)).hexdigest()
    except OSError:
        rules_hash = None
    return {"rules_hash": rules_hash, "cctao_version": _version(ports, top)}


def _version(ports: LandingPorts, top: Path) -> str | None:
    slot, _places = ports.find_tool("codeteam-slot")
    if slot is None:
        return None
    try:
        r = ports.run_tool([slot, "cctao", "--version"], cwd=top)
    except OSError:
        return None
    return r.stdout.strip() if r.returncode == 0 else None
