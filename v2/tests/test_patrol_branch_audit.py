# codechi:test rit
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest
from dan.model.patrol import BranchLeftovers
from dan.patrol import findings as patrol


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        pytest.param(RuntimeError("git read failed"), "branch audit skipped (RuntimeError: git read failed)", id="raise"),
        pytest.param(None, None, id="clean"),
    ],
)
def test_findings_branch_audit(patrol_inputs, error, expected):
    t = SimpleNamespace(root=Path("/team"), lab=False)
    team = SimpleNamespace(t=t, dir=Path("/team/v2"), manifest="fake.toml",
                           team_json=lambda: {"lanes": {"z": {}}}, held=lambda lane: False,
                           halted=lambda: False)
    store = SimpleNamespace(pending=lambda held=True: [])
    ports = patrol_inputs("/team/land/wo")
    with mock.patch.object(ports.ledger, "branch_leftovers", side_effect=error, return_value=BranchLeftovers([], [], [])):
        flags = patrol.findings(ports, team, {}, {}, store, 1_000_000.0)

    if expected:
        assert expected in flags
    else:
        assert not any(line.startswith("BRANCHES") or "branch audit skipped" in line for line in flags)


def test_branch_groups_keep_order_and_limit(patrol_inputs):
    ports = patrol_inputs("/team")
    ports.ledger.local.extend(["l1", "l2"])
    ports.ledger.remote.extend(["r1", "r2", "r3"])
    ports.ledger.unmirrored.extend(["u1", "u2"])
    team = SimpleNamespace(t=SimpleNamespace(root=Path("/team"), m={}), dir=Path("/team/v2"),
                           manifest="fake.toml", team_json=lambda: {"lanes": {}})
    lines = patrol.findings(ports, team, {}, {}, SimpleNamespace(pending=lambda held: []))
    assert lines == ["BRANCHES: 2 here and 3 on GitHub outside the rule, 2 not mirrored "
                     "(codeteam branch-audit lists them): l1, l2, r1, r2, r3, u1"]
