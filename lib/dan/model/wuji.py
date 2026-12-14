"""Dan's supported Wuji release and evidence requirements."""
import re

from .errors import JjError

ACTOR = "codeteam-land"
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
    # The refusal's held-lock line, or None. On ccwuji 0.9.1, and on 0.9.3 with WUJI_FOLDERS_WAIT_SECS=0
    # (Wuji's wait False), folders.lock answers outcome "busy", exit 4,
    # "the lock <path>/<name>.lock is held by pid N ...; nothing ran", at once; oplog.lock answers outcome
    # "failed", exit 5, "the op log's lock: <path>/oplog.lock is held by pid N ...", after ccwuji's own ~10 s wait.
    # On 0.9.3 after-publish reports a held join-<zone>.lock as outcome "zone-held", exit 3, in `held`, with the line
    # "zone <z> not moved: join-<z> is held by ...", which this does not match.
    if answer.get("ok") is True:
        return None
    return next((line for line in answer.get("lines", ()) if ".lock is held by" in line), None)
