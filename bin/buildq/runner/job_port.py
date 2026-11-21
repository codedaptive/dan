from __future__ import annotations

from pathlib import Path

_PORTS: dict = {}  # Cache only Cargo.toml/Package.swift walk results; recheck misses as folders and packages can appear.


def job_port(j: dict) -> str | None:
    """Return the port for a zone-test-one job (key "one <DIR> ..."), or None for other jobs.

    A DIR containing "/rust" is rust; otherwise a missing worktree or DIR falls back to swift. For an existing DIR,
    walk up to the worktree root for Cargo.toml or Package.swift; return rust or swift for the first found, else None.
    Jobs with the same port in the same worktree wait for each other to avoid sharing a build database or target folder.
    """
    key = j.get("key") or ""
    if not key.startswith("one "):
        return None
    d = key.split()[1] if len(key.split()) > 1 else ""
    if "/rust" in d:
        return "rust"
    wt = j.get("worktree")
    if not wt:
        return "swift"
    at = (wt, d)
    if at not in _PORTS:
        root = Path(wt)
        p = root / d
        port = "swift" if not p.exists() else None      # a DIR that is not there: the old answer
        while p.exists() and port is None:
            if (p / "Cargo.toml").exists():
                port = "rust"
                _PORTS[at] = port
            elif (p / "Package.swift").exists():
                port = "swift"
                _PORTS[at] = port
            if p == root or root not in p.parents:
                break
            p = p.parent
        return port
    return _PORTS[at]
