# codechi:test zit
"""Evidence on each landing attempt and the combined set."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from dan.landing.queue import members as jobs
from dan.landing.queue import merge, submit
from dan.testing.landing_queue import queue_ports


INTEGRATION = "test-move: no build; the moved tests run in the integration step"
VALIDATION = "test-move: no build; the moved tests run at Stage 6"


def move(group):
    path = f"A/tests/{group}/test_x.py"
    return {"path": path, "from": "A/tests/unit/test_x.py", "to": path, "group": group}


def record(wo, group):
    return {"wo": wo, "zone": "A", "tree": "/fake", "moved_tests": [move(group)]}


def stamp(members):
    with patch.object(jobs, "queue_notices"):
        return jobs.stamp_members(Mock(), SimpleNamespace(), members, [r["wo"] for r, _ in members], [], [], None, 0, ports=queue_ports())


@pytest.mark.parametrize("members,label,no_build", [
    ([(record("a", "validation"), "test-move"), (record("b", "integration"), "test-move")], INTEGRATION,
     [VALIDATION, INTEGRATION]),
    ([(record("a", "validation"), "test-move")], VALIDATION, [VALIDATION]),
    ([({"wo": "a"}, "comment-only"), (record("b", "integration"), "test-move")], INTEGRATION, None),
    ([({"wo": "a", "no_build": "stale"}, None), (record("b", "integration"), "test-move")], None, [None, None]),
], ids=["mixed-groups", "validation-only", "comment-and-move", "building-member"])
def test_stamp_label(members, label, no_build):
    assert (stamp(members) or None) == label
    if no_build is not None:
        assert [rec.get("no_build") for rec, _ in members] == no_build


@pytest.mark.parametrize("group,owners,zones", [
    ("integration", ["B"], ["B"]), ("integration", ["B", "C"], ["B", "C"]),
    ("integration", [], ["A"]), ("validation", [], []),
])
def test_move_owed_by_all_tied_owners_or_work_order_zone(group, owners, zones):
    row = record("one", group) | {"files": [], "tip": "tip"}
    team = SimpleNamespace(zones={name: ["A/tests"] for name in owners})
    label = INTEGRATION if group == "integration" else VALIDATION
    note, entry = jobs.stage2_entry(team, "one", [(row, "test-move")], "base", [], "now", label, ports=queue_ports())
    assert note == f" ({label})" and entry["zones"] == zones
    assert ("integration" in entry) == (group == "integration")
    if owners:
        assert entry["files"] == ["A/tests/integration/test_x.py"]


@pytest.mark.parametrize("label", ["docs-only", False])
def test_building_members_owe_one_integration_over_combined_files(label):
    members = [({"wo": name, "tip": name.upper(), "files": ["common", name]}, label) for name in ("a", "b")]
    note, entry = jobs.stage2_entry(None, "a", members, "base", ["A"], "now", label, ports=queue_ports())
    assert entry["wos"] == ["a", "b"]
    if label:
        assert "integration" not in entry and "files" not in entry
    else:
        assert entry["integration"] == "owed" and entry["files"] == ["a", "b", "common"]
        assert "integration step owed" in note


@pytest.mark.parametrize("by_name,document,proof,expected", [
    (True, False, False, True), (True, False, True, False), (True, True, False, False),
    (False, False, False, False),
])
def test_set_recomputes_proof_for_each_member(monkeypatch, by_name, document, proof, expected):
    team = SimpleNamespace(m={"env": {"CODETEAM_KINDS_BY_NAME": int(by_name)}}, save_wo=Mock())
    ports = queue_ports()
    ports.carried_check = Mock(return_value=None)
    records = [dict(wo=w, tree="/"+w, zone=w, stage2=[1], slow_tests=True, moved_tests=[1], units_on_merge=True)
               for w in ("a", "b")]
    monkeypatch.setattr(jobs, "_refuse_unlandable_set", Mock(return_value=records))
    monkeypatch.setattr(jobs, "put_back_set_merge", Mock())
    monkeypatch.setattr(jobs, "check_work_order", Mock(return_value=["src"]))
    monkeypatch.setattr(jobs, "no_build_kind", Mock(return_value="docs-only" if document else None))
    current = Mock(return_value=proof)
    monkeypatch.setattr(jobs, "current_units", current)
    jobs.checked_members(team, ["a", "b"], ports=ports)
    for rec in records:
        assert not rec["stage2"] and "slow_tests" not in rec and "moved_tests" not in rec
        assert rec.get("units_on_merge", False) == expected
    assert [c.args[1] for c in current.call_args_list] == ([Path("/a"), Path("/b")] if by_name and not document else [])
    assert team.save_wo.call_count == 2


@pytest.mark.parametrize("switch,current", [(True, True), (True, False), (False, False)])
def test_merged_units_run_once_per_owed_zone(monkeypatch, switch, current):
    team = SimpleNamespace(m={"env": {"CODETEAM_KINDS_BY_NAME": int(switch)}})
    members = [(dict(zone=z, tree="/first", units_on_merge=z == "A"), None) for z in ("A", "A", "B")]
    probe = Mock(return_value=current)
    run, stage = Mock(), Mock(return_value=True)
    monkeypatch.setattr(merge, "current_units", probe)
    monkeypatch.setattr(merge, "test_units", run)
    monkeypatch.setattr(merge, "stage2_steps", stage)
    monkeypatch.setattr(merge, "unit_record_steps", Mock(return_value=[("tests", "run")]))
    merge.prove_set_units(team, members, ["src"], ports=queue_ports())
    assert [c.args[2] for c in probe.call_args_list] == (["A"] if switch else ["A", "B"])
    assert stage.call_count == int(switch and not current)
    assert run.call_count == (0 if switch else 2)


def test_combined_failure_restores_branch_before_propagating(monkeypatch):
    members = [({"tree": "/tree", "branch": "wo/a"}, None), ({"tree": "/b"}, None)]
    ports = queue_ports()
    git = Mock()
    monkeypatch.setattr(merge, "merge_set_tips", Mock(side_effect=SystemExit(2)))
    monkeypatch.setattr(merge, "git", git)
    with pytest.raises(SystemExit) as error:
        merge.check_combined_members(None, members, "base", ports=ports)
    assert error.value.code == 2
    git.assert_called_once_with(ports, "/tree", "checkout", "-q", "wo/a")


def test_invalid_fix_precedes_stage_admission(monkeypatch):
    ports = queue_ports()
    ports.term_handlers = Mock(side_effect=AssertionError)
    monkeypatch.setattr(submit, "v54_unmoved", Mock(return_value=False))
    check = Mock(side_effect=SystemExit(5))
    monkeypatch.setattr(submit, "check_fix_ids", check)
    with pytest.raises(SystemExit):
        submit.cmd_land(None, SimpleNamespace(untested=False, fixes=["unknown"]), ports=ports)
    check.assert_called_once_with(ports, None, ["unknown"])


def test_failed_check_saves_each_members_own_files_without_queueing(monkeypatch):
    team = SimpleNamespace(repo="repo", integration="integration", save_wo=Mock())
    members = [(dict(wo=w, tree=w), None) for w in ("a", "b")]
    monkeypatch.setattr(submit, "checked_members", Mock(return_value=members))
    monkeypatch.setattr(submit, "out", lambda p, tree, *args: "tip-" + tree)
    monkeypatch.setattr(submit, "own_base", Mock(return_value="base"))
    monkeypatch.setattr(submit, "changed_files", lambda p, tree, base: [tree])
    monkeypatch.setattr(submit, "merge_checked_base", Mock())
    monkeypatch.setattr(submit, "check_combined_members", Mock(side_effect=SystemExit(3)))
    with pytest.raises(SystemExit):
        submit.check_and_queue(team, None, ["a", "b"], ports=queue_ports())
    assert [c.args[0]["files"] for c in team.save_wo.call_args_list] == [["a"], ["b"]]


def test_duplicate_rejected_before_reading_work_orders():
    with pytest.raises(SystemExit):
        jobs._refuse_unlandable_set(None, ["a", "a"], ports=queue_ports())
