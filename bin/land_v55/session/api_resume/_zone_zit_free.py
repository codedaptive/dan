from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


@host.contextlib.contextmanager
def _zone_zit_free(t: Team, zone: str) -> Iterator[bool]:
    """Hold the zone's ZIT lock if it is free, never waiting: yield True while holding it, False when another holder
    has it or the repository has no state folder. Only taking the lock is guarded, so an error raised in the caller's
    body is never read as a held lock."""
    from dan.model.errors import JjError
    from dan.program.wujiflow import workflow

    with host.contextlib.ExitStack() as stack:
        try:
            stack.enter_context(workflow().zit_try_lock(t.repo, f"zone/{zone}"))
        except JjError:
            yield False
        else:
            yield True
