from pathlib import Path

import codeteam_launchd


def launchd_reinstall(label: str, plist: Path, uid: int, run=None, sleep=None,
                      wait_s: float = 20.0, poll_s: float = 0.2, retry_s: float = 2.0) -> str | None:
    return codeteam_launchd.reinstall(label, plist, uid, run=run, sleep=sleep, wait_s=wait_s, poll_s=poll_s, retry_s=retry_s).reason
