"""What a test of DIR can touch: its package and the local packages it depends on by path."""
import os
import re as _re

from zone_tool.rust_reads import rust_reads


def _package_of(root, d):
    """The folder at or above DIR that holds a Package.swift or Cargo.toml, or None when there is none inside the
    worktree or it is the worktree itself."""
    rroot = root.resolve()
    p = (root / d).resolve()
    while not ((p / "Package.swift").exists() or (p / "Cargo.toml").exists()):
        if p == rroot or rroot not in p.parents:
            return None
        p = p.parent
    return None if p == rroot else p


def _names_child(q, child):
    """Whether a line of package Q's Swift sources or tests, other than a // comment, names the folder child/."""
    pat = _re.compile(rf"(^|[^\w./-]|\.\./){_re.escape(child)}/")
    return any(not line.lstrip().startswith("//") and pat.search(line)
               for f in [*q.glob("Sources/**/*.swift"), *q.glob("Tests/**/*.swift")]
               for line in f.read_text(errors="replace").splitlines())


# A Swift package's own Rust port (a child folder with a Cargo.toml and no Package.swift that no Swift source or
# test names) is the other port, not something Swift tests can touch: a Rust-only commit leaves the Swift records
# current (Bob, 2026-11-04: the full Swift set was rerun after every Rust commit). It is written into the scope as
# "<package>!<child>" so code_hash leaves it out, and its manifest is not followed. Applied to every Swift package
# on the walk; a Rust test's scope (DIR inside the crate) is unchanged.
def _rust_ports(q, swift_root):
    """The names of package Q's unused Rust ports, in order; none unless the walk started at a Swift package
    (swift_root) and Q is one."""
    if not (swift_root and (q / "Package.swift").exists()):
        return []
    children = sorted(c for c in q.iterdir() if c.is_dir() and (c / "Cargo.toml").exists()
                      and not (c / "Package.swift").exists())
    return [child.name for child in children if not _names_child(q, child.name)]


def _path_deps(q, ports):
    """The folders package Q's manifests name by path: its own Package.swift and Cargo.toml and those one folder
    down, leaving out the manifests of its unused Rust ports (ports) and paths to a file or a source file."""
    mans = [q / "Package.swift", q / "Cargo.toml"] + sorted(q.glob("*/Package.swift")) + sorted(
        m for m in q.glob("*/Cargo.toml") if m.parent.name not in ports)
    out = []
    for man in mans:
        if not man.is_file():
            continue
        for m in _re.finditer(r'\bpath\s*[:=]\s*"([^"]+)"', man.read_text(errors="replace")):
            t = (man.parent / m.group(1)).resolve()
            if t.is_file() or t.suffix in (".rs", ".swift"):
                continue
            out.append(t)
    return out


def _walk(p, rroot, depth, swift_root):
    """The walk from package P through its path dependencies (to depth, or all of them with None): the folders
    reached, the folders their crates' Rust sources read (rust_reads), and each reached package's unused Rust ports
    by folder."""
    seen, reads, excl, todo = set(), set(), {}, [(p, 0)]
    while todo:
        q, level = todo.pop()
        try:
            rel = str(q.resolve().relative_to(rroot))
        except ValueError:
            continue                        # outside the worktree: ZONE_KEY_DIRS covers pins
        if rel in seen:
            continue
        seen.add(rel)
        # A direct dependency's unused Rust port stays out too: a dependent's Swift cannot reach a twin its kit never
        # names (D509, Orc-Moot #4458: Rust-only sets ran every Swift dependent's tests at landing).
        ports = _rust_ports(q, swift_root)
        if ports:
            excl[rel] = ports
        if depth is not None and level >= depth:
            continue                        # a direct dependency: in the scope, its own dependencies not
        if (q / "Cargo.toml").is_file():
            reads |= rust_reads(q, rroot)
        todo += [(t, level + 1) for t in _path_deps(q, ports)]
    return seen, reads, excl


def scope_dirs(root, d, depth=None):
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
    p = _package_of(root, d)
    if p is None:
        return None
    seen, reads, excl = _walk(p, root.resolve(), depth, (p / "Package.swift").exists())
    extra = [e.strip().strip("/") for e in os.environ.get("ZONE_SCOPE_ALWAYS", "scripts").split(":") if e.strip()]
    return [f"{d}!{'!'.join(excl[d])}" if d in excl else d for d in sorted(seen | reads | set(extra))]
