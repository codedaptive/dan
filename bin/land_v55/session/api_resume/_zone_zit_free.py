from __future__ import annotations

import fcntl

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


@host.contextlib.contextmanager
def _raising_try_lock(path: Path) -> Iterator[None]:
    """flock the path without waiting: BlockingIOError while another holder has it. Closing the file releases it.
    codeteam_jj._try_exclusive yields a bool instead of raising, so zit_lock would count a held lock as taken."""
    with open(path, "a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


@host.contextlib.contextmanager
def _zone_zit_free(t: Team, zone: str) -> Iterator[bool]:
    """Hold the zone's ZIT lock if it is free, never waiting: yield True while holding it, False when another holder
    has it or the repository has no .jj folder. Only taking the lock is guarded, so an error raised in the caller's
    body is never read as a held lock."""
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_jj
    with host.contextlib.ExitStack() as stack:
        try:
            stack.enter_context(codeteam_jj.zit_lock(t.repo, f"zone/{zone}", lock=_raising_try_lock))
        except (BlockingIOError, codeteam_jj.JjError):
            yield False
        else:
            yield True
