from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


@host.contextlib.contextmanager
def registry_txn(t):
    """Read, change and save the registry under one lock. A read held across slow
    work (make warm, an /exit wait) and saved afterwards erased the pids procreg
    recorded meanwhile (2026-10-21: nine lanes left at "launching" with no pid)."""
    import fcntl
    f = open(host.registry_file(t).parent / "registry.lock", "a")
    try:
        fcntl.flock(f, fcntl.LOCK_EX)
        reg = host.load_json(host.registry_file(t), {})
        yield reg
        host.save_json(host.registry_file(t), reg)
    finally:
        f.close()
