import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol
from codeteam2.program import v1


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        pytest.param(RuntimeError("git read failed"), "branch audit skipped (RuntimeError: git read failed)", id="raise"),
        pytest.param(None, None, id="clean"),
    ],
)
def test_findings_branch_audit(error, expected):
    t = SimpleNamespace(root=Path("/team"), lab=False)
    team = SimpleNamespace(t=t, dir=Path("/team/v2"), manifest="fake.toml",
                           team_json=lambda: {"lanes": {"z": {}}}, held=lambda lane: False,
                           halted=lambda: False)
    store = SimpleNamespace(pending=lambda held=True: [])
    findings_module = importlib.import_module("codeteam2.patrol.findings")
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(Path, "exists", return_value=False), \
            mock.patch.object(v1, "branch_leftovers", side_effect=error, return_value=([], [], [], 0, 0, 0)), \
            mock.patch.object(patrol, "work_order_records", return_value=[]), \
            mock.patch.object(patrol, "running_lands", return_value=set()), \
            mock.patch.object(patrol, "lane_lines", return_value=[]), \
            mock.patch.object(patrol, "stalled_work_orders", return_value=[]), \
            mock.patch.object(patrol, "waiting_reviews", return_value=[]), \
            mock.patch.object(patrol, "queue_refusals", return_value=[]), \
            mock.patch.object(patrol, "team_idle", return_value=None), \
            mock.patch.object(patrol, "patrol_squash_held", return_value=[]), \
            mock.patch.object(findings_module, "patrol_stalled_waits", return_value=[]), \
            mock.patch.object(findings_module, "exception_lines", return_value=[]):
        flags = patrol.findings(team, {}, {}, store, 1_000_000.0)

    if expected:
        assert expected in flags
    else:
        assert not any(line.startswith("BRANCHES") or "branch audit skipped" in line for line in flags)
