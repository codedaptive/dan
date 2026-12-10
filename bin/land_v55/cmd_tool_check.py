"""cmd_tool_check: the tool-check command, tool_check at the git top of the current folder."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# tool_check's could-not-run exit, for a folder whose git top cannot be read.
COULD_NOT_RUN = 2


def cmd_tool_check(team: Team, a: object) -> None:
    """Run tool_check at the git top of the current folder on a.paths, its findings and result recorded under a.wo's
    key (tool_check_key), and exit through sys.exit with its exit. When git rev-parse fails the check could not run:
    the last line is "tool-check: REFUSED: the check could not run: <why>" and the exit is 2."""
    try:
        git = host.subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        why = f"git rev-parse --show-toplevel exited {git.returncode}: {git.stderr.strip()}" if git.returncode else ""
    except OSError as e:
        why = f"git rev-parse: {e}"
    if why:
        print(f"tool-check: REFUSED: the check could not run: {why}")
        host.sys.exit(COULD_NOT_RUN)
    host.sys.exit(host.tool_check(team, host.Path(git.stdout.strip()), a.wo, a.paths))
