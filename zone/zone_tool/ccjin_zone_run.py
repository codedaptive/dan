"""zone-tool test on a ccjin team (ccjin_zone_test)."""
import os
import subprocess
import sys
from pathlib import Path

from zone_tool._zone_dir import _zone_dir
from zone_tool.ccjin_checks import ccjin_test
from zone_tool.ccjin_command_run import ccjin_command_run, narrowing_words
from zone_tool.ccjin_exit import NO_VERDICT
from zone_tool.ccjin_run_log import ccjin_run_log
from zone_tool.ccjin_widen_call import ccjin_widen_call
from zone_tool.is_assignment import is_assignment
from zone_tool.is_ccjin_run import is_ccjin_run
from zone_tool.is_zone_target import is_zone_target
from zone_tool.run_group import test_group


def ccjin_zone_test(root: Path, scope: str | None, cmd: list[str]) -> int:
    """Run cmd through ccjin_command_run for narrowed runs and existing non-zone folders.
    Otherwise run the declared checks for the scope (default: the lane's zone) and test group.
    Runs naming check ids widen the request folder for coverage, then narrow it back."""
    if os.environ.get("CODETEAM_LANDING") == "1" and is_ccjin_run(cmd):
        if narrowing_words():
            print("zone-tool: a narrowed landing ccjin run cannot be keyed; run it unnarrowed", file=sys.stderr)
            return NO_VERDICT
        rc = subprocess.run(["env", *cmd] if is_assignment(cmd[0]) else cmd, cwd=root).returncode
        return rc if rc in (0, 1) else NO_VERDICT
    target = scope or _zone_dir()
    call = ccjin_widen_call(ccjin_run_log, root)
    if narrowing_words() or (
            (root / target).is_dir() and not is_zone_target(os.environ, root, target)):
        return ccjin_command_run(root, cmd, call)
    return ccjin_test(root, target, test_group(), call, os.environ)
