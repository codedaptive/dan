import signal
from pathlib import Path

from dan.landing.landing.refusal_fault import refusal_fault
from dan.landing.shared.commands import die
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

DEADLINE_S = 60
_BATCH_SIZE = 100


def commit_objects(ports: LandingPorts, team: Team, repo: Path, ids: list[str],
                   branch: str) -> list[str]:
    ordered = sorted(ids)
    commits = []
    for start in range(0, len(ordered), _BATCH_SIZE):
        try:
            result = ports.proc.run(
                ["git", "cat-file", "--batch-check=%(objectname) %(objecttype)"],
                cwd=repo,
                stdin=("\n".join(ordered[start:start + _BATCH_SIZE]) + "\n").encode(),
                timeout=DEADLINE_S,
            )
        except ProcessError as error:
            if error.timeout is None:
                die(ports, str(error), 1)
            reason = (
                f"cannot check squash sources for {branch}: git cat-file --batch-check "
                f"made no progress in {DEADLINE_S} s and was killed"
            )
            refusal_fault(ports, team, repo, reason, DEADLINE_S)
            die(ports, reason, 1)
        if result.returncode:
            die(ports, f"cannot check squash sources for {branch}: {_failure(result)}", 1)
        commits.extend(line.removesuffix(" commit") for line in result.text().splitlines() if line.endswith(" commit"))
    return commits


def _failure(result: Result) -> str:
    reason = result.error_text().strip()
    if reason:
        return reason
    code = result.returncode
    if code < 0:
        name = next((s.name for s in signal.Signals if s == -code), f"signal {-code}")
        ended = f"killed by {name} (exit {code})"
    else:
        ended = f"exit {code}"
    return f"git cat-file {ended}; stdout: {result.text().strip()[-500:] or '(empty)'}"
