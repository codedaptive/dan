# make_has_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def make_has_check(returncode: int, stderr: str) -> bool:
    return returncode == 0 or "No rule to make target" not in stderr
