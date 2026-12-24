from pathlib import Path

from dan.landing.docs_pass.assessment import guard_walls
from dan.paths.landing import receipt_path
from dan.landing.reach.paths import in_zone
from dan.landing.review.history import own_commits
from dan.landing.review.requests import tool_made_reason
from dan.landing.shared.commands import out
from dan.landing.shared.tool_made import tool_made
from dan.paths.walls import generated_crossing
from dan.ports.landing import LandingPorts
from dan.zone.workspace import generated_key


def stamp_cut_paths(team, rec: dict, *, ports: LandingPorts) -> set[str]:
    """The document paths a docs-stamp cut recorded as its own (rec's stamp_docs), when the cut carries the tool's
    three marks (SPEC v5.5 §8 step 6): a docs-stamp- name, a tool made_by value, and the Made-By trailer on each of
    its own commits, at least one (tool_made_reason). Otherwise none."""
    if not rec.get("wo", "").startswith("docs-stamp-") or not tool_made(rec.get("made_by")):
        return set()
    commits = own_commits(team, out(ports, rec["tree"], "rev-parse", "HEAD"), [], [], ports=ports)
    messages = [out(ports, rec["tree"], "show", "-s", "--format=%B", c) for c in commits]
    if not commits or not tool_made_reason(rec, messages, ports=ports):
        return set()
    return set(rec.get("stamp_docs") or ())


def outside_walls(team, rec: dict, files: list[str], *, ports: LandingPorts) -> list[str]:
    """Of files, those outside the work order's zone, read as the zone guard reads its walls (SPEC v5.5 §17: each zone
    keeps its own walls; §18 step 3, "Three readings of the walls"). A receipt file (receipt_path: validation/jin/
    or .jin/ at the repo root) is outside for every zone, ahead of every rule below (§18 step 3, "Check receipts").
    For an orc work order, the files inside a code package folder of its tree, except that a docs-stamp cut carrying
    the tool's three marks may change its own recorded document paths there (stamp_cut_paths; any other file in a
    package, an after step's included, is still outside). For any other zone, a file is outside
    when the manifest's orchestrator_owns names it, before the zone's other rules; otherwise it is inside when it lies
    in the zone, or is the zone's reference doc in the guard's reference folders, a lock file or a lane_shared path.
    For a walled whole-repo lane, a file the guard's own refused_by gives to another owner is outside first (another
    lane's area or reference doc, or no lane's). With the walls unreadable, only a file in the zone is inside.
    Generated files cross in g1_outside_walls."""
    if rec["zone"] == "orc":
        own = stamp_cut_paths(team, rec, ports=ports)
        return [f for f in files if receipt_path(f) or (f not in own and _in_code_package(rec["tree"], f, ports=ports))]
    walls = guard_walls(ports, team, rec["zone"])
    return [f for f in files if receipt_path(f) or not _inside_walls(team, rec["zone"], walls, f, ports=ports)]


def _inside_walls(team, zone: str, walls, f: str, *, ports: LandingPorts) -> bool:
    """f is inside zone's walls (outside_walls' rule for a non-orc zone)."""
    if walls is None:
        return in_zone(team, f, zone)
    if walls.orchestrator_owned(f):
        return False
    if walls.walled():
        from dan.paths import walls as lane_walls
        if lane_walls.refused_by(f, walls) is not None:
            return False
    if in_zone(team, f, zone):
        return True
    return walls.owns_doc(f) or walls.lockfile(f) or walls.lane_shared_path(f)


def _in_code_package(tree: str, f: str, *, ports: LandingPorts) -> bool:
    """f lies in a code package folder of tree: a folder strictly below the tree root holding Cargo.toml,
    Package.swift or pyproject.toml, by the orchestrator guard's own rule (dan.hooks.zone_guard.code_package_folder)."""
    return ports.code_package_folder(ports.files, Path(tree) / f, tree) is not None


def crossing_files(paths: list[str], walls, generated: dict) -> set[str]:
    """Of paths, the generated files past walls that generated_crossing lets cross because another of paths is one of
    their inputs (SPEC v5.5 §18), less those the manifest's orchestrator_owns names."""
    return {f for f in generated_crossing(paths, walls, generated)[0] if not walls.orchestrator_owned(f)}


def g1_outside_walls(team, rec: dict, files: list[str], *, ports: LandingPorts) -> list[str]:
    outside = outside_walls(team, rec, files, ports=ports)
    if not outside:
        return outside
    walls = guard_walls(ports, team, rec["zone"])
    generated = generated_key(team.manifest, files=ports.files) if walls is not None else None
    crossing = crossing_files(files, walls, generated) if generated else set()
    crossing = {p for p in crossing if not receipt_path(p)}
    return [f for f in outside if f not in crossing]
