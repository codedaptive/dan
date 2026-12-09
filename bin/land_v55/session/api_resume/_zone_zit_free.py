from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


@host.contextlib.contextmanager
def _zone_zit_free(t: Team, zone: str) -> Iterator[bool]:
    """Hold the zone's ZIT lock if it is free, never waiting: yield True while holding it, False when another holder
    has it or the repository has no state folder. Only taking the lock is guarded, so an error raised in the caller's
    body is never read as a held lock."""
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_jj
    with host.contextlib.ExitStack() as stack:
        try:
            stack.enter_context(codeteam_jj.zit_try_lock(t.repo, f"zone/{zone}"))
        except codeteam_jj.JjError:
            yield False
        else:
            yield True
