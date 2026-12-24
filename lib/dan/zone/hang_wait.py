"""Wait for completion, cancellation or a hang, without an absolute runtime limit."""

from collections.abc import Callable

from dan.paths.env_name import env_name
from dan.timefmt.env_seconds import env_seconds


def hang_wait(pid: int, watch, clock: Callable[[], float],
              sample: Callable[[], dict[int, float] | None], poll: float, *, ports,
              stopped: Callable[[], bool] | None = None) -> tuple[int | None, str | None]:
    """Return the exit, a hang reason, or neither when the job was stopped."""
    if stopped is not None:
        poll = min(poll, env_seconds(env_name("CODETEAM_BUILDQ_TICK"), 1, env=ports.env))
    while (code := ports.proc.wait(pid, timeout=poll)) is None:
        if stopped is not None and stopped():
            return None, None
        t = clock()
        watch.sample(t, sample())
        if (reason := watch.hung(t)) is not None:
            return None, reason
    return code, None
