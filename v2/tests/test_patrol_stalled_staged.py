# codechi:test rit
"""Staged trees are not reported as stalled: STALLED WORK ORDER lines and STALLED WAIT targets."""
from types import SimpleNamespace

import pytest
from dan.patrol.patrol_stalled_waits import patrol_stalled_waits
from dan.patrol.staged_trees import staged_trees
from dan.patrol.stalled_work_orders import stalled_work_orders
from dan.testing.patrol_records import work_tree


@pytest.fixture
def staged_team(patrol_inputs, tmp_path):
    root = tmp_path / "team"
    ports = patrol_inputs(root / "land/wo")
    team = SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": False}})
    def build(zone, wo, ledgers, age):
        for lane, text in ledgers.items():
            directory = root / "workcrews" / lane
            ports.files.ensure_folder(directory)
            ports.files.write_text(directory / ".ledger.md", text)
        tree = root / "wo" / zone / wo
        now = ports.clock.now()
        ports.ledger.activity[tree] = now - age
        base = work_tree(ports, tree, now - age)
        return SimpleNamespace(team=team, ports=ports, land_dir=root / "land", now=now,
                               lanes={k: {} for k in ledgers},
                               record={"tree": str(tree), "zone": zone, "wo": "repair", "base": base})
    return build


@pytest.fixture
def stalled_staged_case(staged_team, request):
    stage, ids, name = request.param
    return staged_team("alpha", name, {"alpha": f"repair · {stage} · {ids}\n"}, 7200)


@pytest.fixture
def staged_wait_case(staged_team, request):
    zone, wo, ledgers = request.param
    case = staged_team(zone, wo, ledgers, 12 * 3600)
    case.record["wo"] = wo
    return case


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
    staged = staged_trees(case.ports, case.team, {"alpha": {}}, frozenset())
    lines = stalled_work_orders(case.ports, case.land_dir, {"alpha": "absent"}, {}, {}, case.now,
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
    lines = patrol_stalled_waits(case.ports, case.team, case.lanes, [case.record], frozenset(), frozenset(), case.now, {})
    if expected_prefix is None:
        assert lines == []
    else:
        assert len(lines) == 1
        assert lines[0].startswith(expected_prefix)
