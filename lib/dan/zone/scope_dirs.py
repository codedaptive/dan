"""What a test of DIR can touch: its package and the local packages it depends on by path."""
import os
import re as _re

from dan.zone.package_of import package_of
from dan.zone.rust_reads import rust_reads
from dan.zone.storage import children, is_dir, is_file, matches


def _names_child(q, child, *, ports):
    """Whether a line of package Q's Swift sources or tests, other than a // comment, names the folder child/."""
    pat = _re.compile(rf"(^|[^\w./-]|\.\./){_re.escape(child)}/")
    return any(not line.lstrip().startswith("//") and pat.search(line)
               for f in [*matches(q, "Sources/**/*.swift", ports=ports), *matches(q, "Tests/**/*.swift", ports=ports)]
               for line in ports.files.read_text(f, errors="replace").splitlines())


# A Swift package's own Rust port (a child folder with a Cargo.toml and no Package.swift that no Swift source or
# test names) is the other port, not something Swift tests can touch: a Rust-only commit leaves the Swift records
# current (Bob, 2026-11-04: the full Swift set was rerun after every Rust commit). It is written into the scope as
# "<package>!<child>" so code_hash leaves it out, and its manifest is not followed. Applied to every Swift package
# on the walk; a Rust test's scope (DIR inside the crate) is unchanged.
def _rust_ports(q, swift_root, *, ports):
    """The names of package Q's unused Rust ports, in order; none unless the walk started at a Swift package
    (swift_root) and Q is one."""
    if not (swift_root and ports.files.exists(q / "Package.swift")):
        return []
    folders = sorted(c for c in children(q, ports=ports) if is_dir(c, ports=ports) and ports.files.exists(c / "Cargo.toml")
                      and not ports.files.exists(c / "Package.swift"))
    return [child.name for child in folders if not _names_child(q, child.name, ports=ports)]


def _path_deps(q, excluded, *, ports):
    """The folders package Q's manifests name by path: its own Package.swift and Cargo.toml and those one folder
    down, leaving out the manifests of its unused Rust ports (ports) and paths to a file or a source file."""
    mans = [q / "Package.swift", q / "Cargo.toml"] + sorted(matches(q, "*/Package.swift", ports=ports)) + sorted(
        m for m in matches(q, "*/Cargo.toml", ports=ports) if m.parent.name not in excluded)
    out = []
    for man in mans:
        if not is_file(man, ports=ports):
            continue
        for m in _re.finditer(r'\bpath\s*[:=]\s*"([^"]+)"', ports.files.read_text(man, errors="replace")):
            t = ports.files.resolve(man.parent / m.group(1))
            if is_file(t, ports=ports) or t.suffix in (".rs", ".swift"):
                continue
            out.append(t)
    return out


def _walk(p, rroot, depth, swift_root, *, ports):
    """The walk from package P through its path dependencies (to depth, or all of them with None): the folders
    reached, the folders their crates' Rust sources read (rust_reads), and each reached package's unused Rust ports
    by folder."""
    seen, reads, excl, todo = set(), set(), {}, [(p, 0)]
    while todo:
        q, level = todo.pop()
        try:
            rel = str(ports.files.resolve(q).relative_to(rroot))
        except ValueError:
            continue                        # outside the worktree: ZONE_KEY_DIRS covers pins
        if rel in seen:
            continue
        seen.add(rel)
        # A direct dependency's unused Rust port stays out too: a dependent's Swift cannot reach a twin its kit never
        # names (D509, Orc-Moot #4458: Rust-only sets ran every Swift dependent's tests at landing).
        excluded = _rust_ports(q, swift_root, ports=ports)
        if excluded:
            excl[rel] = excluded
        if depth is not None and level >= depth:
            continue                        # a direct dependency: in the scope, its own dependencies not
        if is_file(q / "Cargo.toml", ports=ports):
            reads |= rust_reads(q, rroot, ports=ports)
        todo += [(t, level + 1) for t in _path_deps(q, excluded, ports=ports)]
    return seen, reads, excl


def scope_dirs(root, d, depth=None, *, ports):
    """What a test of DIR can touch (2026-11-01, Bob: a test runs once and not again unless something that
    touches it changed): the package that holds DIR, every local package it depends on by path
    (Package.swift `path: "..."`, Cargo.toml `path = "..."`, followed through each one, and the manifests one
    folder down, so a Swift package's rust/ crate brings its own dependencies), plus ZONE_SCOPE_ALWAYS
    (default `scripts`, the test runner). None means the whole worktree: no manifest found, or the
    package is the repo itself. depth=1: the package's direct path dependencies only, not followed through (the
    landing gate's reach, Bob 2026-11-09: change X and B calls X, test X and B, not A, which calls B)."""
    d = os.path.normpath(d or ".").strip("/")
    if d in ("", "."):
        return None
    p = package_of(root, d, ports=ports, tracked=ports.git)
    if p is None:
        return None
    seen, reads, excl = _walk(p, ports.files.resolve(root), depth, ports.files.exists(p / "Package.swift"), ports=ports)
    extra = [e.strip().strip("/") for e in ports.env.get("ZONE_SCOPE_ALWAYS", "scripts").split(":") if e.strip()]
    return [f"{d}!{'!'.join(excl[d])}" if d in excl else d for d in sorted(seen | reads | set(extra))]
