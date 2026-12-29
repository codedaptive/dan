import fnmatch
import os
from collections.abc import Iterable
from pathlib import Path

from dan.landing.landing.cargo_package import cargo_package
from dan.landing.landing.kit_crates import MANIFESTS, kit_crates
from dan.landing.landing.roots_of_group import roots_of_group
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.kinds import kinds_by_name
from dan.testsel.scope import doc_entries, reached_roots
from dan.zone.storage import is_file


def lane_rec(team, zone):
    for lane in team.m.get("lanes", []):
        if (lane.get("name") or os.path.basename(lane.get("path", ""))) == zone:
            return lane
    return {}


def test_folder(ports: LandingPorts, tree: str | Path, folder: str, path_lane: bool) -> bool:
    if folder.strip("/") in ("", "."):
        return False
    p = Path(tree) / folder
    if not ports.files.is_dir(p):
        return False
    return (
        path_lane
        or any(ports.files.exists(p / m) for m in ("Package.swift", "Cargo.toml", "pyproject.toml", "tests", "Tests"))
        or any(f"/{t}/" in f"/{folder}/" for t in ("tests", "Tests", "__tests__"))
    )


def changed_roots(ports: LandingPorts, tree: str | Path, folder: str, files: Iterable[str], *,
                  memo: dict[Path, str | None] | None = None) -> list[str]:
    d = folder.strip("/")
    if d in ("", ".") or any(c in d for c in "*?["):
        return []
    below = [f for f in files if f.startswith(d + "/")]
    if below and cargo_package(Path(tree), d, ports=ports, memo=memo):
        return [d]
    roots = []
    for f in below:
        parts = f[len(d) + 1 :].split("/")[:-1]
        for i in range(1, len(parts) + 1):
            candidate = d + "/" + "/".join(parts[:i])
            if any(is_file(Path(tree) / candidate / m, ports=ports) for m in MANIFESTS):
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


def _left_out(ports: LandingPorts, tree, d, skip, memo):
    if _skipped(d, skip):
        return True
    package = cargo_package(Path(tree), d.strip("/"), ports=ports, memo=memo)
    return package is not None and _skipped(package, skip)


def _owned_roots(ports: LandingPorts, team, tree, zone, skip, files, memo):
    lane = lane_rec(team, zone)
    owned = team.zones.get(zone, [])
    roots = [
        d for d in owned
        if test_folder(ports, tree, d, _own_path(lane, d)) and not _left_out(ports, tree, d, skip, memo)
    ]
    for d in owned:
        if d not in roots and files:
            roots += [
                r
                for r in changed_roots(ports, tree, d, files, memo=memo)
                if r not in roots and not _left_out(ports, tree, r, skip, memo)
            ]
    return roots


def _with_rust(ports: LandingPorts, tree, roots, skip):
    """Each root followed by every child package of its package root (kit_crates), leaving out one already listed
    or skipped."""
    with_rust = []
    for d in roots:
        extra = [
            c for c in kit_crates(ports, tree, d) if c not in roots and c not in with_rust and not _skipped(c, skip)
        ]
        with_rust += [d] + extra
    return with_rust


def _reached(ports: LandingPorts, team, tree, roots, files):
    """The roots, in order, that a changed file reaches: code through each root's scope_dirs at reach's depth (cached
    per folder), a document only through doc_entries."""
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
    reached = set(reached_roots(roots, code, scope)) | set(
        reached_roots(roots, papers, lambda d: doc_entries(d, scope(d), is_package))
    )
    return [d for d in roots if d in reached]


def test_folders(
    ports: LandingPorts, team: Team, tree: str | Path, zone: str, group: str, files: Iterable[str] = (), *,
    memo: dict[Path, str | None] | None = None,
) -> list[str]:
    skip = team.c("skip_tests", []) if group == "unit" else []
    files, memo = list(files), {} if memo is None else memo
    roots = _with_rust(ports, tree, _owned_roots(ports, team, tree, zone, skip, files, memo), skip)
    roots = roots_of_group(ports, tree, roots, group, kinds_by_name(team.m.get("env", {})), memo=memo)
    return _reached(ports, team, tree, roots, files) if files else roots
