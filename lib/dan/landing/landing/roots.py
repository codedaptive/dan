import fnmatch
import os
from collections.abc import Iterable
from pathlib import Path

from dan.landing.landing.changed_crates import changed_crates
from dan.landing.landing.roots_of_group import roots_of_group
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.kinds import kinds_by_name
from dan.testsel.scope import doc_entries, reached_roots
from dan.zone.storage import children, is_file


def lane_rec(team, zone):
    for lane in team.m.get("lanes", []):
        if (lane.get("name") or os.path.basename(lane.get("path", ""))) == zone:
            return lane
    return {}


def test_folder(ports: LandingPorts, tree: str | Path, folder: str, path_lane: bool) -> bool:
    if folder.strip("/") in ("", "."):
        return False  # a whole-repo lane has no test folder of its own
    p = Path(tree) / folder
    if not ports.files.is_dir(p):
        return False
    return (
        path_lane
        or any(ports.files.exists(p / m) for m in ("Package.swift", "Cargo.toml", "pyproject.toml", "tests", "Tests"))
        or any(f"/{t}/" in f"/{folder}/" for t in ("tests", "Tests", "__tests__"))
    )


def changed_roots(ports: LandingPorts, tree: str | Path, folder: str, files: Iterable[str]) -> list[str]:
    """The packages below an owned folder that hold a file the landing changed: for each changed file under it, the
    outermost folder between the two with a Package.swift, Cargo.toml or pyproject.toml. A file directly in the
    folder, or in no package, adds nothing: the type check covers it. A folder that only holds a tests folder is no
    root here: moot's test command runs packages only, so for scripts/repo_sync Stage 2 asked for a record no command
    could make (Orc-Moot #4528, D527)."""
    d = folder.strip("/")
    if d in ("", ".") or any(c in d for c in "*?["):
        return []
    roots = []
    for f in files:
        if not f.startswith(d + "/"):
            continue
        parts = f[len(d) + 1 :].split("/")[:-1]
        for i in range(1, len(parts) + 1):
            candidate = d + "/" + "/".join(parts[:i])
            if any(
                is_file(Path(tree) / candidate / m, ports=ports)
                for m in ("Package.swift", "Cargo.toml", "pyproject.toml")
            ):
                roots.append(candidate)
                break
    return list(dict.fromkeys(roots))


def _own_path(lane, d):
    """Whether folder d is a test root by being the lane's path: a glob lane's every folder, else only its own path."""
    # Only the lane's own path is a test root by being its path; an owned folder (moot-mgr's docs/specs/moot-mgr)
    # needs a package or a tests folder like any other (Orc-Moot #3844, 2026-11-11).
    own = lane.get("path", ".").strip("/") or "."
    return "glob" in lane or (own != "." and d.strip("/") == own)


def _skipped(d, skip):
    """Whether folder d matches one of the skip_tests globs (skip)."""
    return any(fnmatch.fnmatch(d.strip("/"), g.strip("/")) for g in skip)


def _owned_roots(ports: LandingPorts, team, tree, zone, skip, files):
    """The zone's owned folders that are test roots, then below each owned folder that is not, the packages holding
    a changed file (changed_roots), in that order and leaving out the skipped ones."""
    lane = lane_rec(team, zone)
    owned = team.zones.get(zone, [])
    roots = [d for d in owned if test_folder(ports, tree, d, _own_path(lane, d)) and not _skipped(d, skip)]
    for d in owned:
        if d not in roots and files:
            roots += [r for r in changed_roots(ports, tree, d, files) if r not in roots and not _skipped(r, skip)]
    return roots


_MANIFESTS = ("Package.swift", "Cargo.toml", "pyproject.toml")


def _kit_crates(ports: LandingPorts, tree, root):
    """The child packages of root when root is a package (a Package.swift, Cargo.toml or pyproject.toml): each direct
    child folder holding a git-tracked Package.swift, Cargo.toml or pyproject.toml, once each, in name order. Git is
    asked only when a direct child holds one on disk. Empty for any other root."""
    kit, top = Path(tree) / root, root.strip("/")
    if not any(is_file(kit / m, ports=ports) for m in _MANIFESTS):
        return []
    on_disk = [
        c.name
        for c in children(kit, ports=ports)
        if ports.files.is_dir(c) and any(is_file(c / m, ports=ports) for m in _MANIFESTS)
    ]
    if not on_disk:
        return []
    tracked = {
        parts[0]
        for f in ports.git_index.files(str(tree), paths=(top,))
        if len(parts := f[len(top) + 1 :].split("/")) == 2 and parts[1] in _MANIFESTS
    }
    return [f"{top}/{name}" for name in sorted(on_disk) if name in tracked]


def _with_rust(ports: LandingPorts, tree, roots, skip):
    """Each root followed by every child package of its package root (_kit_crates), leaving out one already listed
    or skipped."""
    with_rust = []
    for d in roots:
        extra = [
            c for c in _kit_crates(ports, tree, d) if c not in roots and c not in with_rust and not _skipped(c, skip)
        ]
        with_rust += [d] + extra
    return with_rust


def _reached(ports: LandingPorts, team, tree, roots, files, base):
    """The roots, in order, that a changed file reaches: code through each root's scope_dirs at reach's depth (cached
    per folder) or through a crate at or above the root that a changed Cargo.toml or Cargo.lock names
    (changed_crates; every root when it cannot tell), a document only through doc_entries."""
    zt, depth = ports.zone_tool(), None if team.c("reach", "direct") == "chain" else 1
    scopes = {}

    def scope(d):
        if d not in scopes:
            scopes[d] = zt.scope_dirs(Path(tree), d, depth=depth)
        return scopes[d]

    def is_package(d):
        return any(is_file(Path(tree) / d / m, ports=ports) for m in ("Package.swift", "Cargo.toml"))

    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code = [f for f in files if not f.endswith(docs)]
    papers = [f for f in files if f.endswith(docs)]
    crates = changed_crates(ports, tree, code, base)
    if crates is None:
        return roots
    reached = set(reached_roots(roots, code, scope, crates)) | set(
        reached_roots(roots, papers, lambda d: doc_entries(d, scope(d), is_package), [])
    )
    return [d for d in roots if d in reached]


def test_folders(
    ports: LandingPorts, team: Team, tree: str | Path, zone: str, group: str, files: Iterable[str] = (),
    base: str | None = None,
) -> list[str]:
    """The zone's test roots: each owned folder that is one, and below an owned folder that is not (a whole-repo lane's
    tools/, scripts/, distribution/), the packages that hold a file the landing changed (files; changed_roots, D527).
    Creator for Bob, #4276, Q-tooling-roots (c), 2026-11-14: moot tooling's packages ran at no landing stage, and Bob's
    rule is to test the changed kit at landing; a landing that touches no such root runs none of them. Each root is
    followed by every child package of its package root (_kit_crates). With files, only the roots whose dependency scope
    (zone-tool's scope_dirs at reach's depth) holds a changed file are kept (reached_roots; Bob's ruling on creator
    #4379, D491), in both groups, and each root at or below a crate that a changed Cargo.toml or Cargo.lock names
    against base (changed_crates). A document (docs_only_suffixes) reaches a root only through the root's own folder or
    a folder that is no other package (doc_entries, D509): a dependency's AGENTS.md is not its dependents'. With no
    files (G4's zone_tests, unit_folders' loose-test check), every root."""
    skip = team.c("skip_tests", []) if group == "unit" else []
    files = list(files)
    roots = _with_rust(ports, tree, _owned_roots(ports, team, tree, zone, skip, files), skip)
    if group == "integration":
        roots = roots_of_group(ports, tree, roots, group, kinds_by_name(team.m.get("env", {})))
    return _reached(ports, team, tree, roots, files, base) if files else roots
