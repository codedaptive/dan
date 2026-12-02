from pathlib import Path

import codeteam_launchd


def launchd_retire_old_label(label: str, agents: Path, uid: int, run=None, sleep=None) -> bool:
    return codeteam_launchd.retire_old_label(label, agents, uid, run=run, sleep=sleep)
