from pathlib import Path

from dan.model.errors import GitError, ProcessError
from dan.ports.landing import LandingPorts


def literal_git(ports: LandingPorts, cwd: str | Path, *args: str, ok: tuple[int, ...] = (0,)) -> bytes:
    """Run git in cwd with every pathspec read literally, whatever the process environment holds, and return its
    stdout. GitError when git cannot run or its exit code is not in ok."""
    try:
        result = ports.proc.run(["git", "-C", str(cwd), *args],
                                env={**ports.environment(), "GIT_LITERAL_PATHSPECS": "1"}, stdin=None)
    except ProcessError as error:
        raise GitError(f"git {args[0]} in {cwd}: {error}") from error
    if result.returncode not in ok:
        raise GitError(f"git {args[0]} in {cwd} exited {result.returncode}: "
                       f"{result.error_text().strip()}",
                       result.returncode, result.stdout, result.stderr)
    return result.stdout
