import os
import subprocess


def runner_problems(stem: str, run=subprocess.run, uid: int | None = None) -> list[str]:
    uid = os.getuid() if uid is None else uid
    problems = []
    for runner, problem in (("land", "landing queue runner not running"),
                            ("recheck", "recheck runner not running"),
                            ("validate", "validation runner not running")):
        r = run(["launchctl", "print", f"gui/{uid}/com.bob.codeteam-{runner}.{stem}"],
                capture_output=True, text=True)
        if r.returncode or "state = running" not in r.stdout:
            problems.append(problem)
    return problems
