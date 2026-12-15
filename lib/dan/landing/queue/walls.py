import json
import re
from pathlib import Path

from dan.landing.checks.proof import proven
from dan.landing.docs_pass.assessment import guard_walls
from dan.paths.landing import receipt_path
from dan.manifest.reader import runs_ccjin
from dan.landing.reach.paths import in_zone
from dan.landing.review.history import own_commits
from dan.landing.review.requests import tool_made_reason
from dan.landing.shared.commands import git, out
from dan.manifest.landing import jin2
from dan.paths.walls import generated_crossing
from dan.ports.landing import LandingPorts
from dan.zone.storage import is_file
from dan.zone.workspace import generated_key


def stamp_cut_paths(team, rec: dict, *, ports: LandingPorts) -> set[str]:
    """The document paths a docs-stamp cut recorded as its own (rec's stamp_docs), when the cut carries the tool's
    three marks (SPEC v5.5 §8 step 6): a docs-stamp- name, made_by codeteam-land, and the Made-By trailer on each of
    its own commits, at least one (tool_made_reason). Otherwise none."""
    if not rec.get("wo", "").startswith("docs-stamp-") or rec.get("made_by") != "codeteam-land":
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
    Generated files cross in g1_outside_walls, and accepted receipts too on a team that tests through ccjin
    (runs_ccjin, jin_receipts_passing; nothing under .jin/)."""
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


def jin_receipts_passing(tree: str, files: list[str], *, ports: LandingPorts) -> set[str]:
    """Of files, those G1's walls let cross as ccjin receipts (SPEC v5.5 §18 step 3, "Check receipts"). Only a path
    validation/jin/<folder>/<name> is considered, for a folder holding an accepted receipt (_accepted): a <stem>.json
    in the tree passes when stem is that receipt; a tests-<h>.txt in the tree passes when that receipt's file names h as
    its tests list or its earlier list (the list a rerun whose test names changed replaced); a <stem>.json or
    tests-<stem>.txt the request removes passes when stem is 16 lowercase hex digits and the commit at the tree's HEAD
    holds any receipt of the same check in that folder, even under a different name. Any other name,
    a deeper path and everything under .jin/ never pass. ccjin is not called when no file has the form
    validation/jin/<folder>/<name>; ccjin not found, or an answer without a checks list, lets nothing pass."""
    from dan.jin.crossing import passing

    def status(root):
        ccjin, _ = ports.find_tool("ccjin")
        if ccjin is None:
            return {}
        try:
            return json.loads(ports.receipts.capture(str(root), ["status", "--json"], stdin=None).stdout)
        except ValueError:
            return {}

    def head_blobs(root, prefix):
        listing = git(ports, root, "ls-tree", "HEAD", prefix, check=False).stdout
        return (path for meta, _, path in (line.partition("\t") for line in listing.splitlines())
                if meta.split()[1:2] == ["blob"])

    return passing(tree, files, status=status, exists=ports.files.exists, read_text=ports.files.read_text,
                   matches=lambda parent, pattern: [p for p in ports.files.glob(parent, pattern) if is_file(p, ports=ports)],
                   head_blobs=head_blobs)


def g1_outside_walls(team, rec: dict, files: list[str], *, ports: LandingPorts) -> list[str]:
    """G1's walls verdict (SPEC v5.5 §18 step 3): outside_walls, less each generated file whose input the same change
    edits (the manifest's [land] generated table), unless orchestrator_owns names it, less each ccjin receipt and
    tests list the receipt rule lets cross (jin_receipts_passing, read in rec's tree) on a team that tests through
    ccjin (runs_ccjin); on any other team no receipt crosses. The receipt rule applies whether or not the zone has
    walls or the manifest a generated table."""
    outside = outside_walls(team, rec, files, ports=ports)
    if not outside:
        return outside
    walls = guard_walls(ports, team, rec["zone"])
    generated = generated_key(team.manifest, files=ports.files) if walls is not None else None
    crossing = crossing_files(files, walls, generated) if generated else set()
    if jin2(team.m):
        tree = Path(rec["tree"])
        crossing = {p for p in crossing if not receipt_path(p)}
        removed = {p for p in outside if re.fullmatch(r"validation/jin/[^/]+/(?:[a-f0-9]{16}\.json|tests-[a-f0-9]{16}\.txt)", p)
                   and not ports.files.exists(tree / p) and not ports.files.is_link(tree / p)}
        if removed and proven(ports, team, tree, "HEAD")["exit"] == 0:
            crossing |= removed
    elif runs_ccjin(team):
        crossing |= jin_receipts_passing(rec["tree"], [f for f in outside if f not in crossing], ports=ports)
    return [f for f in outside if f not in crossing]
