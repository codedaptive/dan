"""Staged trees are not reported as stalled: STALLED WORK ORDER lines and STALLED WAIT targets."""
import pytest

from conftest import integration_module
from codeteam2 import patrol
from codeteam2.patrol_stalled_waits import patrol_stalled_waits
from codeteam2.program import v1

pytestmark = integration_module


@pytest.mark.parametrize(
    "stalled_staged_case, expect_stalled",
    [
        pytest.param(("waits for review", "-", "repair"), False, id="work-order-staged"),
        pytest.param(("working", "-", "repair"), True, id="work-order-unstaged"),
        pytest.param(("waits for review", "agent-123", "agent-123"), False, id="agent-staged"),
        pytest.param(("working", "agent-123", "agent-123"), True, id="agent-unstaged"),
    ],
    indirect=["stalled_staged_case"],
)
def test_staged_trees_are_not_reported_stalled(stalled_staged_case, expect_stalled):
    case = stalled_staged_case
    staged = patrol.staged_trees(v1, case.team, {"alpha": {}}, frozenset())
    lines = patrol.stalled_work_orders(case.land_dir, {"alpha": "absent"}, {}, {}, case.now,
                                      records=[case.record], staged=staged)
    if expect_stalled:
        assert len(lines) == 1
        assert lines[0].startswith("alpha: STALLED WORK ORDER repair,")
    else:
        assert lines == []


@pytest.mark.parametrize(
    "staged_wait_case, expected_prefix",
    [
        pytest.param(
            ("alpha", "agent-123", {
                "alpha": "fix-thing · waits for review · agent-123\nother · waits for agent-123 · -\n",
                "shared": "",
            }), None, id="agent-tree-staged"),
        pytest.param(
            ("shared", "warm-clone-mtimes", {
                "land": "warm-clone-mtimes · waits-for-v55-switch · -\n",
                "shared": "waiter · waits for warm-clone-mtimes · -\n",
            }), "shared: STALLED WAIT on warm-clone-mtimes:", id="same-name-other-lane"),
    ],
    indirect=["staged_wait_case"],
)
def test_stalled_wait_exempts_only_the_staged_tree(staged_wait_case, expected_prefix):
    case = staged_wait_case
    lines = patrol_stalled_waits(case.team, case.lanes, [case.record], frozenset(), frozenset(), case.now, {})
    if expected_prefix is None:
        assert lines == []
    else:
        assert len(lines) == 1
        assert lines[0].startswith(expected_prefix)
