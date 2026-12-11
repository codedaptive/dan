from pathlib import Path

import codeteam_launchd
from codeteam_runner_jobs import OLD_LABEL_PREFIX


def launchd_old_prefix_labels(program: Path, agents: Path) -> list[tuple[str, Path]]:
    return codeteam_launchd.old_prefix_labels(OLD_LABEL_PREFIX, agents, program)
