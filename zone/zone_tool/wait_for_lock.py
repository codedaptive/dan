"""Take the run lock, saying at a set interval while blocked that a run is already going."""
from collections.abc import Callable


SINGLE_WAIT = "zone-test: a run is already going in this worktree; waiting for its result"


def wait_for_lock(try_lock: Callable[[], bool], clock: Callable[[], float],
                  sleep: Callable[[float], None], say: Callable[[str], None],
                  every: float, poll: float) -> None:
    """Acquire the lock, with wait output scheduled every interval while blocked."""
    if try_lock():
        return
    say(SINGLE_WAIT)
    last_said = clock()
    while True:
        sleep(poll)
        if try_lock():
            return
        if clock() - last_said >= every:
            say(SINGLE_WAIT)
            last_said = clock()
