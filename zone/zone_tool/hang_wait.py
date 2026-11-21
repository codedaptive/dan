"""Wait for a run to finish or for the hang watch to call it hung, with no absolute runtime limit."""
import subprocess
from collections.abc import Callable

import codeteam_hang


def hang_wait(proc: subprocess.Popen, watch: codeteam_hang.HangWatch, clock: Callable[[], float],
              sample: Callable[[], dict[int, float] | None], poll: float) -> tuple[int | None, str | None]:
    """Wait for completion or a hang decision, without an absolute runtime limit."""
    while True:
        try:
            return proc.wait(timeout=poll), None
        except subprocess.TimeoutExpired:
            t = clock()
            watch.sample(t, sample())
            reason = watch.hung(t)
            if reason is not None:
                return None, reason
