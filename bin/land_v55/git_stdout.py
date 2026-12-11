"""git_stdout: one git read whose failure is a RuntimeError, for the tool-check records."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def git_stdout(cwd: Path, *args: str) -> str:
    """The stdout of git args run in cwd (land's git, check off), stripped. Raises RuntimeError naming the command when
    git exits non-zero or cannot start."""
    try:
        run = host.git(cwd, *args, check=False)
    except OSError as e:
        raise RuntimeError(f"git {args[0]}: {e}") from e
    if run.returncode:
        raise RuntimeError(f"git {' '.join(args)} exited {run.returncode} in {cwd}: {run.stderr.strip()}")
    return run.stdout.strip()
