from pathlib import Path

import codeteam_launchd


def launchd_reinstall(label: str, plist: Path, uid: int, run=None, sleep=None,
                      poll_s: float = 0.2, retry_s: float = 2.0) -> str | None:
    return codeteam_launchd.reinstall(label, plist, uid, run=run, sleep=sleep, poll_s=poll_s, retry_s=retry_s).reason
