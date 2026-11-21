# reach: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def reach(team, tree, files, base: str | None = None):
    """The zones whose tests the change reaches: the zones that hold a changed file, and every zone whose package
    depends on one of them directly by path (Bob, 2026-11-09: change X and B calls X, test X and B, not A, which
    calls B; zone-tool's scope at depth 1). A zone folder with no package manifest has the whole tree as its scope,
    so the zone is reached by every change, unless it holds documents alone (docs_only_suffixes; an owned document
    file, or a folder of nothing else, empty included), which is its own scope (D589), or its lane declares `deps`
    (D422, Orc-Codeteam-jj #4183): then such a folder or owned file is its own scope, an owned glob matches what it
    matches, and the folders of the zones it names join its scope (theirs too, through them, under reach = "chain").
    A test file (is_test_file, plus the team's [land] test_globs) that a zone owns reaches that zone only, the zone
    with the most specific owned entry holding it (owning_zone): its own test target reads it, not every package
    whose scope covers its folder (D491).
    A file in no zone's scope reaches every zone, with two exceptions (D486, unscoped_reach): a document
    (docs_only_suffixes) reaches nothing, as a landing of documents alone runs no tests; a Cargo.lock reaches the
    zones holding the crates it changes since `base`, when that is known. A contract file ([land.contracts]) reaches
    its consumers as well, test file or not. [land] reach = "chain" follows every package through the dependency
    chain."""
    zt = zone_tool()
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
        if d not in (".", "") and not p.exists():
            return []
        sc = zt.scope_dirs(root, d, depth=depth)
        if sc is not None:
            return sc
        kids = sorted(c.name for c in p.iterdir() if c.is_dir() and ((c / "Package.swift").exists()
                                                                     or (c / "Cargo.toml").exists())) \
            if d not in (".", "") and p.is_dir() else []
        if not kids:
            return documents_only(d, p, docs, Path.is_file, os.walk)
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
        if declared.get(z) is None:          # no deps declared: the package rule alone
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
    hit = set()
    # Contract files (spec v5 §4): a schema, file format, config key or wire protocol listed in [land.contracts] with
    # its consumers; a diff touching one runs every consumer's tests, whatever the path reach finds.
    for pat, consumers in (team.cfg.get("contracts") or {}).items():
        if any(f == pat or fnmatch.fnmatch(f, pat) for f in files):
            hit.update(z for z in consumers if z in team.zones)
    def owners(f):
        return {z for z, cl in closures.items() if any(in_scope(f, c) for c in cl)}
    test_globs = team.c("test_globs", [])
    for f in files:
        owner = owning_zone(team.zones, f, in_scope) if is_test_file(f, test_globs) else None
        if owner is not None:
            hit.add(owner)
            continue
        found = owners(f) or unscoped_reach(tree, f, base, docs, owners)
        if found is None:
            return sorted(filter(closures.get, closures))    # not a zone with nothing in this tree
        hit |= found
    return sorted(hit)
