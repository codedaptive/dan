"""Wait for a run to finish or for the hang watch to call it hung, with no absolute runtime limit."""

from collections.abc import Callable


def hang_wait(pid: int, watch, clock: Callable[[], float],
              sample: Callable[[], dict[int, float] | None], poll: float, *, ports) -> tuple[int | None, str | None]:
    """Wait for completion or a hang decision, without an absolute runtime limit."""
    while (code := ports.proc.wait(pid, timeout=poll)) is None:
        t = clock()
        watch.sample(t, sample())
        if (reason := watch.hung(t)) is not None:
            return None, reason
    return code, None
