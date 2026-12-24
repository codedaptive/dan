from __future__ import annotations

from pathlib import Path

import dan.landing.folders.partners as folders_partners
from dan.landing.folders.retirement import gone_workspace
from dan.ports.landing import LandingPorts


def release_member(ports: LandingPorts, name: str, rec: dict, merges: list[str]) -> None:
    tree = rec["tree"]
    if gone_workspace(ports, Path(tree)):
        ports.emit(f"set {name}: {rec['wo']} not released: {tree} is not a git work tree")
        return
    if not ports.files.is_dir(Path(tree)):
        return
    result = ports.history.release_folder(tree)
    if result.outcome != "released":
        return
    for partner in merges:
        ports.emit(f"set {name}: {rec['wo']} drops its partner merge {partner} in {tree}")
    if base := result.base or folders_partners.wuji_base(ports, tree):
        rec["base"] = rec["zone_boundary"] = base
