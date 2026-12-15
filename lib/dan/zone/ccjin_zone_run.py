"""zone-tool test on a ccjin team (ccjin_zone_test)."""
import sys
from functools import partial
from pathlib import Path

from dan.zone._zone_dir import _zone_dir
from dan.zone.ccjin_checks import ccjin_test
from dan.zone.ccjin_command_run import ccjin_command_run, narrowing_words
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.ccjin_nested import run_env
from dan.zone.ccjin_run_log import ccjin_run_log
from dan.zone.ccjin_widen_call import ccjin_widen_call
from dan.zone.is_assignment import is_assignment
from dan.zone.is_ccjin_run import is_ccjin_run
from dan.zone.is_zone_target import is_zone_target
from dan.zone.run_group import test_group
from dan.zone.storage import is_dir


def ccjin_zone_test(root: Path, scope: str | None, cmd: list[str], *, ports) -> int:
    """Run cmd through ccjin_command_run for narrowed runs and existing non-zone folders.
    Otherwise run the declared checks for the scope (default: the lane's zone) and test group.
    Runs naming check ids widen the request folder for coverage, then narrow it back."""
    if ports.env.get("CODETEAM_LANDING") == "1" and is_ccjin_run(cmd):
        if narrowing_words(ports=ports):
            print("zone-tool: a narrowed landing ccjin run cannot be keyed; run it unnarrowed", file=sys.stderr)
            return NO_VERDICT
        rc = ports.jin.execute(root, ["env", *cmd] if is_assignment(cmd[0]) else cmd, env=run_env(root, ports=ports))
        return rc if rc in (0, 1) else NO_VERDICT
    target = scope or _zone_dir(ports=ports)
    call = ccjin_widen_call(partial(ccjin_run_log, ports=ports), root, ports=ports)
    if narrowing_words(ports=ports) or (
            is_dir(root / target, ports=ports) and not is_zone_target(ports.env, root, target, ports=ports)):
        return ccjin_command_run(root, cmd, call, ports=ports)
    return ccjin_test(root, target, test_group(ports.env), call, ports.env, ports=ports)
