"""One hang-watch poll's sample for a test run: the machine load and the run's tree CPU."""
import subprocess

import codeteam_hang

from zone_tool.load_span import LoadSpan


def hang_sample(proc: subprocess.Popen, load: LoadSpan) -> dict[int, float] | None:
    """The per-poll sampler hang_wait calls: its load sample rides the poll the hang watch already makes."""
    load.sample()
    return codeteam_hang.tree_cpu(proc.pid)
