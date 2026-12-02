import os
import subprocess

from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX


def runner_problems(stem: str, run=subprocess.run, uid: int | None = None) -> list[str]:
    """The team's landing, recheck and validation runners that launchd does not show running, as problem lines."""
    uid = os.getuid() if uid is None else uid
    problems = []
    for runner, problem in (("land", "landing queue runner not running"),
                            ("recheck", "recheck runner not running"),
                            ("validate", "validation runner not running")):
        # An installed job keeps its old label until it is reinstalled (land's installers are another lane's), so
        # both prefixes exist side by side for a time: the new job's print alone decides when it answers, and the old
        # job is asked only when the new job's print fails.
        r = _print(run, f"gui/{uid}/{LABEL_PREFIX}.codeteam-{runner}.{stem}")
        if r.returncode:
            r = _print(run, f"gui/{uid}/{OLD_LABEL_PREFIX}.codeteam-{runner}.{stem}")
        if r.returncode or "state = running" not in r.stdout:
            problems.append(problem)
    return problems


def _print(run, job: str) -> subprocess.CompletedProcess:
    return run(["launchctl", "print", job], capture_output=True, text=True)
