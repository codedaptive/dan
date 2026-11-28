"""check_command_run: one run of [land] check_command at a repository's top, for the tool-check command."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def check_command_run(top: Path, command: object, base: str) -> subprocess.CompletedProcess:
    """Run command, [land] check_command's argv with each "{base}" in it replaced by base, in top, and return the
    finished process whatever its exit code. It is given no paths.

    Raises RuntimeError when command is not a non-empty list of str (nothing is run), when the run times out
    (CCTAO_TIMEOUT seconds) or when it cannot be started (OSError)."""
    if not (isinstance(command, list) and command and all(isinstance(part, str) for part in command)):
        raise RuntimeError("[land] check_command is not a non-empty list of strings")
    try:
        return host.subprocess.run([part.replace("{base}", base) for part in command], cwd=top, capture_output=True,
                                   text=True, timeout=host.CCTAO_TIMEOUT)
    except (host.subprocess.TimeoutExpired, OSError) as e:
        raise RuntimeError(f"check_command did not finish: {e}") from e
