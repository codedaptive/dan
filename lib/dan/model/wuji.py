"""Dan's supported Wuji release and evidence requirements."""
import re

from .errors import JjError

MIN_VERSION = (0, 9, 4)
PUBLISH_EVIDENCE = ("ccjin-proven", "g7-passed", "comments-only", "g7-no-new-failure")


def supported_version(answer: dict) -> tuple[int, int, int]:
    need = ".".join(map(str, MIN_VERSION))
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", str(answer.get("version", "")))
    if not match:
        raise JjError(f"cannot read ccwuji version from {answer!r}; need {need} or later")
    major, minor, patch = map(int, match.groups())
    version = major, minor, patch
    if version < MIN_VERSION:
        raise JjError(f"ccwuji {'.'.join(map(str, version))} found; need {need} or later")
    return version


def lock_held(answer) -> str | None:
    """With join_wait_seconds=0, ccwuji 1.3.0 reports a held join-<zone>.lock as busy (exit 4)."""
    if answer.get("ok") is True:
        return None
    return next((line for line in answer.get("lines", ()) if ".lock is held by" in line), None)
