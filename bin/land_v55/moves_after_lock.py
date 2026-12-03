from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


@host.contextmanager
def moves_after_lock(team: Team) -> Iterator[None]:
    """Wrapped around a `with Lock(team)` block, so a publish under the landing lock does not move zones there (SPEC
    v5.5 §8 G8 names only the review's re-read as under it): while the block runs, team.zone_moves_after_lock is a list
    on which publish_landing queues each publish's moves (zone, change, step, cfg) instead of making them. When the
    block ends, normally or by an exception (KeyboardInterrupt aside), the lock is released and every queued publish's
    moves run in publish order (move_published_zones), each even when one before it raised. They run in this process,
    before the `with` statement returns or raises: the lock is free meanwhile, so another process can land, but this
    process's next landing (its command's return, queue-run's next advance_queue pass) starts only after them. The
    block's own exception or non-zero exit then wins; else the first failed move's exception (its SystemExit or other
    Exception) is raised."""
    queued = team.zone_moves_after_lock = []
    try:
        yield
    except (Exception, SystemExit) as e:
        failed = _move_each(team, queued)
        if not isinstance(e, SystemExit) or e.code or failed is None:
            raise
        raise failed from None
    finally:
        del team.zone_moves_after_lock
    failed = _move_each(team, queued)
    if failed is not None:
        raise failed


def _move_each(team: Team, queued: list[tuple[str, str, str, Path]]) -> SystemExit | Exception | None:
    """Run each queued publish's moves in order; the first SystemExit or Exception they raised, or None."""
    first = None
    for zone, change, step, cfg in queued:
        try:
            host.move_published_zones(team, zone, change, step, cfg)
        except (Exception, SystemExit) as e:
            first = e if first is None else first
    return first
