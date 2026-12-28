"""The folders outside a crate that its Rust sources name by a relative path."""
import re as _re

from dan.zone.storage import is_dir, pruned_walk

RUST_READ = _re.compile(r'"([^"\n]*\.\./[^"\n]*)"')


def rust_reads(crate, rroot, *, ports):
    """The folders outside the crate that its Rust sources name by a relative path: each literal is tried from the
    crate folder and from its file's folder, and the nearest existing folder at or above the path goes in the scope,
    unless that is the crate itself, a folder holding the crate, or outside the worktree (Orc-Moot #4268,
    2026-11-14: AriaMcpKit's Rust tests read ../Tests/Conformance/rendered_span_text_fixtures.json, the scope held only
    the crate, and a fixture-only fix answered "nothing these tests touch has changed" with the old FAIL)."""
    crate = ports.files.resolve(crate)
    out = set()
    for sub, files in pruned_walk(crate, skip_dirs={"target"}, ports=ports):
        for name in files:
            if not name.endswith(".rs"):
                continue
            f = crate / sub / name
            for lit in RUST_READ.findall(ports.files.read_text(f, errors="replace")):
                for start in (crate, f.parent):
                    q = ports.files.resolve(start / lit.lstrip("/"))
                    while not is_dir(q, ports=ports) and rroot in q.parents:
                        q = q.parent
                    if rroot not in q.parents or q == crate or crate in q.parents or q in crate.parents:
                        continue
                    out.add(str(q.relative_to(rroot)))
    return out
