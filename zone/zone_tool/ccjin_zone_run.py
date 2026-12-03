"""zone-tool test on a ccjin team (ccjin_zone_test)."""
# Named apart from its symbol: a test_*.py or *_test.py file is collected by pytest and read as a test by
# scripts/interface/is_test_file.py.
import os
from pathlib import Path

from zone_tool._zone_dir import _zone_dir
from zone_tool.ccjin_checks import ccjin_test
from zone_tool.ccjin_command_run import ccjin_command_run
from zone_tool.ccjin_run_log import ccjin_run_log
from zone_tool.ccjin_widen_call import ccjin_widen_call
from zone_tool.count_ccjin_run import count_ccjin_run
from zone_tool.is_zone_target import is_zone_target
from zone_tool.run_group import test_group

# make zone-test-one's narrowing variables: ccjin has no --only, so a run they narrow runs the given command, which
# reads them, as one command check.
_NARROWING = ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS")


def ccjin_zone_test(root: Path, key: str, scope: str | None, cmd: list[str]) -> int:
    """The rc of zone-tool test on a ccjin team for --scope DIR (else the lane's zone, _zone_dir) and cmd, the given
    command. When DIR is an existing folder that is no zone (is_zone_target), or a narrowing variable is non-blank,
    cmd runs as one command check (ccjin_command_run: 0 proven, 1 failed, NO_VERDICT any other exit). Otherwise (a
    zone, the repo root, a file) ccjin_test's rc for DIR at the level the run's group resolves to (ccjin_level;
    integration runs level zone, else level integration): 0 all proven, 1 a check failed, NO_CHECKS when the run
    selects no check at that level, NO_VERDICT for every other end. On an owns lane its zone, or the repo root,
    names the ids the manifest's jin_checks lists for the level, in full; another folder zone its own checks
    (ccjin_selector). No lock and no record: ccjin's receipts are the record. A run whose call ran a check counts one
    whole run of key (count_ccjin_run). A ccjin run in a request folder that names check ids is first widened to the
    files those checks cover, and narrowed back after (ccjin_widen_call)."""
    target = scope or _zone_dir()
    call = ccjin_widen_call(ccjin_run_log, root)
    if any(os.environ.get(name, "").strip() for name in _NARROWING) or (
            (root / target).is_dir() and not is_zone_target(os.environ, root, target)):
        rc, made = ccjin_command_run(root, cmd, call)
    else:
        rc, made = ccjin_test(root, target, test_group(), call, os.environ)
    if made:
        count_ccjin_run(root, key)
    return rc
