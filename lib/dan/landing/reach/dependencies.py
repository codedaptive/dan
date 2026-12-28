from functools import partial
from pathlib import Path

from dan.integration.git_blob_at import git_blob_at
from dan.landing.owners.paths import contract_consumers
from dan.landing.reach.paths import declared_deps, in_scope
from dan.landing.shared.commands import git
from dan.paths.owners import longest_owners
from dan.paths.testfile_rules import is_test_file
from dan.ports.landing import LandingPorts
from dan.testsel.scope import documents_only
from dan.zone.storage import children, is_file
from dan.zone.workspace import cargo_package_folders


def reach(ports: LandingPorts, team, tree, files, base: str | None = None) -> list[str]:
    return reach_with_unplaced(ports, team, tree, files, base)[0]


def reach_with_unplaced(ports: LandingPorts, team, tree, files,
                        base: str | None = None) -> tuple[list[str], list[tuple[str, str]]]:
    """The zones whose tests the change reaches: the zones that hold a changed file, and every zone whose package
    depends on one of them directly by path (Bob, 2026-11-09: change X and B calls X, test X and B, not A, which
    calls B; zone-tool's scope at depth 1). A zone folder with no package manifest has the whole tree as its scope,
    so the zone is reached by every change, unless it holds documents alone (docs_only_suffixes; an owned document
    file, or a folder of nothing else, empty included), which is its own scope (D589), or its lane declares `deps`
    (D422, Orc-Codeteam-jj #4183): then such a folder or owned file is its own scope, an owned glob matches what it
    matches, and the folders of the zones it names join its scope (theirs too, through them, under reach = "chain").
    A test file (is_test_file, plus the team's [land] test_globs) that a zone owns reaches every zone holding it at
    the longest owned entry (longest_owners), so every tied zone runs its tests (moot fact 23bfaa91): their own test
    targets read it, not every package whose scope covers its folder (D491).
    A file in no zone's scope reaches no zone (D486, D615, reach_answer), except a Cargo.lock: it reaches the zones
    holding the crates it changes since `base`.
    A contract file ([land.contracts]) reaches its consumers whatever else it reaches, test file or not.
    [land] reach = "chain" follows every package through the dependency chain."""
    zt = ports.zone_tool()
    root = Path(tree)
    depth = None if team.c("reach", "direct") == "chain" else 1
    declared = declared_deps(team)

    docs = tuple(team.c("docs_only_suffixes", [".md"]))

    def scope(d):
        """A zone folder's scope. Not in this tree: nothing to test. No manifest at the folder but packages one
        folder down (a Rust-only lib's rust/, an app's rust-bench/ and swift-bench/): the folder and each of
        those packages' scopes. No manifest at all: the entry itself when it is a document file or a folder of
        documents alone (never the tree root), else the whole tree."""
        p = root / d
        if d not in (".", "") and not ports.files.exists(p):
            return []
        sc = zt.scope_dirs(root, d, depth=depth)
        if sc is not None:
            return sc
        kids = (
            sorted(
                c.name
                for c in children(p, ports=ports)
                if ports.files.is_dir(c)
                and (ports.files.exists(c / "Package.swift") or ports.files.exists(c / "Cargo.toml"))
            )
            if d not in (".", "") and ports.files.is_dir(p)
            else []
        )
        if not kids:
            return documents_only(d, p, docs, partial(is_file, ports=ports), ports.files.walk)
        return [d] + [x for k in kids for x in (zt.scope_dirs(root, f"{d}/{k}", depth=depth) or [])]

    def deps_of(z):
        """The zones z names; under reach = "chain" also the zones they name, and so on."""
        seen, todo = [], list(declared.get(z) or [])
        while todo:
            d = todo.pop(0)
            if d != z and d not in seen:
                seen.append(d)
                todo += (declared.get(d) or []) if depth is None else []
        return seen

    def closure(z, dirs):
        if declared.get(z) is None:
            return [s.split("!")[0] for d in dirs for s in scope(d)]
        own = []
        for d in dirs:
            if any(ch in d for ch in "*?["):
                own.append(d)
                continue
            sc = scope(d)
            own += [d] if sc == ["."] else [s.split("!")[0] for s in sc]
        return own + [x for dep in deps_of(z) for x in team.zones[dep]]

    closures = {z: closure(z, dirs) for z, dirs in team.zones.items()}
    hit = contract_consumers(team, files)

    def owners(f):
        return {z for z, cl in closures.items() if any(in_scope(f, c) for c in cl)}

    test_globs = team.c("test_globs", [])
    unplaced = set()
    for f in files:
        tied = longest_owners(team.zones, f, in_scope) if is_test_file(f, test_globs) else set()
        if zones := tied or owners(f):
            hit |= zones
            continue
        zones, cause = ports.reach_answer(tree, f, base, docs, owners)
        hit |= zones or set()
        if zones is None and not ports.files.exists(root / f):
            kept = cause if cause and not cause.startswith("missing-") else None
            cause = kept if kept == "unreadable-at-head" else _deleted_lock(ports, root, f, base) or kept
        if cause is not None:
            unplaced.add((f, cause))
    return sorted(hit), sorted(unplaced)


def _deleted_lock(ports: LandingPorts, root: Path, f: str, base: str | None) -> str | None:
    path = root / f
    if path.name != "Cargo.lock":
        return None
    if not cargo_package_folders(path.parent, walk=ports.files.walk, is_file=partial(is_file, ports=ports),
                                 read=ports.files.read_text):
        return None
    if base is None:
        return "missing with no base and crates remaining"
    if git(ports, str(root), "rev-parse", "--verify", "-q", f"{base}^{{commit}}", check=False).returncode:
        return f"base {base} unreadable"
    _, why = git_blob_at(root, base, f, ports)
    if why == "missing":
        return None
    if why == "unreadable":
        return f"lock at {base} unreadable"
    return f"deleted since {base} with crates remaining"
