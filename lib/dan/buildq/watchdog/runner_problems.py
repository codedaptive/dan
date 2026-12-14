from dan.model.errors import LaunchdError
from dan.model.jobs import OLD_PREFIX as OLD_LABEL_PREFIX
from dan.model.jobs import PREFIX as LABEL_PREFIX


def runner_problems(ports, stem: str) -> list[str]:
    problems = []
    for runner, problem in (("land", "landing queue runner not running"),
                            ("recheck", "recheck runner not running"),
                            ("validate", "validation runner not running")):
        status = runner_status(ports.launchd, f"codeteam-{runner}.{stem}")
        if status is None or "state = running" not in status:
            problems.append(problem)
    return problems


def runner_status(launchd, name, *, tolerate_errors=False):
    for prefix in (LABEL_PREFIX, OLD_LABEL_PREFIX):
        try:
            status = launchd.job_status(f"{prefix}.{name}")
        except LaunchdError:
            if not tolerate_errors:
                raise
            continue
        if status is not None:
            return status
    return None
