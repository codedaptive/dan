# def_test_folders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Named def_test_folders, not test_folders: zone-tool runs pytest over any folder holding a test_*.py
# file, and would collect this file as tests.
# Its six private helpers come first: they are called only from test_folders and from each other.

def _own_path(lane, d):
    """Whether folder d is a test root by being the lane's path: a glob lane's every folder, else only its own path."""
    # Only the lane's own path is a test root by being its path; an owned folder (moot-mgr's docs/specs/moot-mgr)
    # needs a package or a tests folder like any other (Orc-Moot #3844, 2026-11-11).
    own = lane.get("path", ".").strip("/") or "."
    return "glob" in lane or (own != "." and d.strip("/") == own)


def _skipped(d, skip):
    """Whether folder d matches one of the skip_tests globs (skip)."""
    return any(fnmatch.fnmatch(d.strip("/"), g.strip("/")) for g in skip)


def _owned_roots(team, tree, zone, skip, files):
    """The zone's owned folders that are test roots, then below each owned folder that is not, the packages holding
    a changed file (changed_roots), in that order and leaving out the skipped ones."""
    lane = lane_rec(team, zone)
    owned = team.zones.get(zone, [])
    roots = [d for d in owned if test_folder(tree, d, _own_path(lane, d)) and not _skipped(d, skip)]
    for d in owned:
        if d not in roots and files:
            roots += [r for r in changed_roots(tree, d, files) if r not in roots and not _skipped(r, skip)]
    return roots


def _kit_crates(tree, root):
    """The crates of root when it is a two-port kit (a Package.swift): each direct child folder holding a Cargo.toml
    and no Package.swift, in name order; the first part of the rule of zone-tool's _rust_ports, which also leaves
    out a crate that a Swift source or test names. Empty for any other root."""
    kit = Path(tree) / root
    if not (kit / "Package.swift").is_file():
        return []
    return [f"{root.strip('/')}/{c.name}" for c in sorted(kit.iterdir())
            if c.is_dir() and (c / "Cargo.toml").is_file() and not (c / "Package.swift").exists()]


def _with_rust(tree, roots, skip):
    """Each root followed by every crate of its two-port kit (_kit_crates), leaving out a crate already listed or
    skipped."""
    with_rust = []
    for d in roots:
        extra = [c for c in _kit_crates(tree, d) if c not in roots and c not in with_rust and not _skipped(c, skip)]
        with_rust += [d] + extra
    return with_rust


def _reached(team, tree, roots, files):
    """The roots, in order, that a changed file reaches: code through each root's scope_dirs at reach's depth (cached
    per folder), a document only through doc_entries."""
    zt, depth = zone_tool(), None if team.c("reach", "direct") == "chain" else 1
    scopes = {}

    def scope(d):
        if d not in scopes:
            scopes[d] = zt.scope_dirs(Path(tree), d, depth=depth)
        return scopes[d]

    def is_package(d):
        return any((Path(tree) / d / m).is_file() for m in ("Package.swift", "Cargo.toml"))
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code = [f for f in files if not f.endswith(docs)]
    papers = [f for f in files if f.endswith(docs)]
    reached = set(reached_roots(roots, code, scope)) | set(
        reached_roots(roots, papers, lambda d: doc_entries(d, scope(d), is_package)))
    return [d for d in roots if d in reached]


def test_folders(team: Team, tree: str | Path, zone: str, group: str, files: Iterable[str] = ()) -> list[str]:
    """The zone's test roots: each owned folder that is one, and below an owned folder that is not (a whole-repo lane's
    tools/, scripts/, distribution/), the packages that hold a file the landing changed (files; changed_roots, D527).
    Creator for Bob, #4276, Q-tooling-roots (c), 2026-11-14: moot tooling's packages ran at no landing stage, and Bob's
    rule is to test the changed kit at landing; a landing that touches no such root runs none of them. Each root is
    followed by every crate of its two-port kit (_kit_crates). With files, only the roots whose dependency scope
    (zone-tool's scope_dirs at reach's depth) holds a changed file are kept (reached_roots; Bob's ruling on creator
    #4379, D491), in both groups. A document (docs_only_suffixes) reaches a root only through the root's own folder or a
    folder that is no other package (doc_entries, D509): a dependency's AGENTS.md is not its dependents'. With no files
    (G4's zone_tests, unit_folders' loose-test check), every root."""
    skip = team.c("skip_tests", []) if group == "unit" else []   # integration folders participate in Stage 2
    files = list(files)
    roots = _with_rust(tree, _owned_roots(team, tree, zone, skip, files), skip)
    return _reached(team, tree, roots, files) if files else roots
