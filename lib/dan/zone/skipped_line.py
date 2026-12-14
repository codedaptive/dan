"""The line that `zone-tool job submit` ends with on a ccjin team when no check runs at this level (skipped_line)."""
from collections.abc import Mapping

from dan.zone.ccjin_exit import NO_CHECKS
from dan.zone.jin_team import jin_team


def skipped_line(rc: int, environ: Mapping[str, str], *, ports) -> int:
    """rc, after printing `zone-test: SKIPPED (no check at this level)` on stdout when rc is NO_CHECKS and the team is
    a ccjin team (jin_team(environ)): make reports zone-tool's 8 as its own exit 2, so a reader of make's output tells
    no check from a failure by this line. The text is a contract, byte for byte. rc is tested first, so the manifest
    is read only for an 8."""
    if rc == NO_CHECKS and jin_team(environ, ports=ports):
        print("zone-test: SKIPPED (no check at this level)", flush=True)
    return rc
