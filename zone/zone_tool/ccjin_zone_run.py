"""zone-tool test on a ccjin team (ccjin_zone_test)."""
# Named apart from its symbol: a test_*.py or *_test.py file is collected by pytest and read as a test by
# scripts/interface/is_test_file.py.
import os
from pathlib import Path

from zone_tool._zone_dir import _zone_dir
from zone_tool.ccjin_checks import ccjin_test
from zone_tool.ccjin_run_log import ccjin_run_log
from zone_tool.count_ccjin_run import count_ccjin_run
from zone_tool.run_group import test_group

# make zone-test-one's narrowing variables; ccjin's first release has no --only, so they reach no check.
_NARROWING = ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS")


def ccjin_zone_test(root: Path, key: str, scope: str | None) -> int:
    """ccjin_test's rc for --scope DIR (else the lane's zone, _zone_dir) at the level the run's group resolves to
    (ccjin_level; integration runs level zone, else level integration): 0 all proven, 1 a check failed, NO_CHECKS
    when the run selects no check at that level, NO_VERDICT for every other end. On an owns lane the zone, or a DIR
    naming the repo root (ccjin_selector), names the ids the manifest's jin_checks lists for the level, in full; any
    other DIR keeps the folder form, `--level <level> <DIR>`. No
    lock, no record and no given command: ccjin's receipts are the record. A run whose whole call ran a check counts
    one whole run of key (count_ccjin_run). A non-blank narrowing variable prints one line saying ccjin runs whole
    checks, and the run goes on whole."""
    if any(os.environ.get(name, "").strip() for name in _NARROWING):
        print("zone-test: ccjin runs whole checks (no --only in this build): PYTEST_ARGS, SWIFT_TEST_ARGS and "
              "CARGO_TEST_ARGS narrow nothing", flush=True)
    rc, made = ccjin_test(root, scope or _zone_dir(), test_group(), ccjin_run_log, os.environ)
    if made:
        count_ccjin_run(root, key)
    return rc
