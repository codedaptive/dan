from __future__ import annotations

from pathlib import Path

import dan.landing.folders.partners as folders_partners
from dan.landing.folders.retirement import gone_workspace
from dan.ports.landing import LandingPorts


def release_member(ports: LandingPorts, name: str, rec: dict, merges: list[str]) -> str | None:
    """Release the request's folder from its partners. Returns why it was kept, or None when it is off them."""
    tree = rec["tree"]
    if gone_workspace(ports, Path(tree)):
        return _kept(ports, name, rec, f"{tree} is not a git work tree")
    if not ports.files.is_dir(Path(tree)):
        return _kept(ports, name, rec, f"{tree} is missing")
    result = ports.history.release_folder(tree)
    if result.outcome == "not-on-partners":
        return None
    if result.outcome != "released":
        return _kept(ports, name, rec, f"ccwuji answered {result.outcome} in {tree}")
    for partner in merges:
        ports.emit(f"set {name}: {rec['wo']} drops its partner merge {partner} in {tree}")
    if base := result.base or folders_partners.wuji_base(ports, tree):
        rec["base"] = rec["zone_boundary"] = base
    return None


def _kept(ports: LandingPorts, name: str, rec: dict, reason: str) -> str:
    ports.emit(f"set {name}: {rec['wo']} not released: {reason}")
    return reason
