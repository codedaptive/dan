"""Run a zone-tool command so that, on a ccjin team, a crash ends with no verdict rather than FAIL."""
import sys
import traceback
from collections.abc import Callable, Mapping

from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.jin_team import jin_team


def exit_on_crash(command: Callable[[list[str]], int], args: list[str], environ: Mapping[str, str], *, ports) -> int:
    """command(args)'s exit code. On a ccjin team (jin_team(environ)) an Exception from it prints its traceback on
    stderr and returns NO_VERDICT, since Python's own exit for an uncaught exception is 1, which the runner settles
    as FAIL (SPEC-build-job-exit §3). A SystemExit that would exit 1, its code 1 or a message (a usage error), does
    the same on a ccjin team: the message, if any, goes to stderr and NO_VERDICT is returned. A SystemExit with code
    None, 0 or another int propagates, as does everything off a ccjin team."""
    try:
        return command(args)
    except SystemExit as e:
        if e.code is None or isinstance(e.code, int) and e.code != 1 or not jin_team(environ, ports=ports):
            raise
        if e.code != 1:
            print(e.code, file=sys.stderr)
        return NO_VERDICT
    except Exception:
        if not jin_team(environ, ports=ports):
            raise
        traceback.print_exc()
        return NO_VERDICT
