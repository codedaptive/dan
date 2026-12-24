# codechi:test zit
from functools import partial
"""Queue selection, evidence and recheck rules over an in-memory team."""
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.integration.zone_steps import zone_steps
from dan.landing.queue import entries, merge, plan, steps
from dan.landing.recheck import advance, results
from dan.landing.recheck.commands import revert_args
from dan.landing.review import orders
from dan.landing.shared import migration
from dan.testing.landing_queue import queue_ports
from landing_cases import assert_slot_command, scope_team


@pytest.fixture
def team():
    root = Path("/team")
    return SimpleNamespace(m={}, dir=root, lab=False, v55=False, repo=root, landing="landing", integration="integration",
                           c=lambda key, default: default, notify=Mock(), log=Mock(),
                           wo_file=lambda name: root / "wo" / f"{name}.json")


@pytest.mark.parametrize("key", ["wo", "tip", "base", "zones", "review"])
def test_every_stage_field_required(key):
    entry = dict(wo="one", tip="tip", base="base", zones=[], review="land")
    assert entries.entry_current(entry)
    del entry[key]
    assert not entries.entry_current(entry)


@pytest.mark.parametrize("broken_notice", [False, True])
def test_prune_keeps_current_groups_unchecked_and_discards_landed(team, broken_notice):
    team.m["seats"] = {"orchestrator": "Orc-Dan2x"}
    ports = queue_ports(team.dir / "wo", team.dir / "queue")
    if broken_notice:
        team.notify.side_effect = OSError("offline")
    for name in ("a", "b", "landed", "ready"):
        row = dict(wo=name, wos=[name], review="land")
        if name == "ready":
            row.update(tip="tip", base="base", zones=[])
        path = team.wo_file(name) if name != "landed" else team.dir / "wo/landed.landed.json"
        ports.files.write_text(path, "{}")
        ports.files.write_text(team.dir / f"queue/{name}.json", json.dumps(row))
    entries.prune_queue(team, ports=ports)
    assert entries.entries(team, ports=ports) == [team.dir / "queue/ready.json"]
    assert sorted(p.stem for p in ports.files.glob(team.dir / "queue-stale", "*.json")) == ["a", "b"]
    team.notify.assert_called_once()
    assert team.notify.call_args.args[:2] == ("Orc-Dan2x", "NOTE")
    assert "a, b" in team.notify.call_args.args[-1]


@pytest.mark.parametrize("legacy", [False, True])
def test_ready_batch_runs_outside_lock_and_legacy_entry_lands_alone(team, monkeypatch, legacy):
    ports = queue_ports(team.dir / "queue")
    ports.files.ensure_folder(team.dir / "restart")
    restart = team.dir / "restart/buildq.json"
    ports.files.write_text(restart, '{"tip": "pending"}')
    ports.retry_gates_open = Mock(return_value=False)
    ports.moves_after_lock = lambda t: nullcontext()
    ports.lane_hold_moved_owed = Mock()
    paths = [team.dir / f"queue/{name}.json" for name in ("a", "b", "held", "pending", "z")]
    for path in paths:
        row = dict(wo=path.stem, review="pending" if path.stem == "pending" else "land", hold=path.stem == "held")
        if path.stem != "z" or not legacy:
            row["integration"] = "owed"
        ports.files.write_text(path, json.dumps(row))
    monkeypatch.setattr(advance, "prune_queue", Mock())
    monkeypatch.setattr(advance, "queue_priorities", Mock(return_value=dict.fromkeys(paths, 0)))
    land = Mock(return_value=0)
    monkeypatch.setattr(advance, "land_entry", land)

    def batch(t, selected):
        token = ports.files.lock(t.dir / "lock", timeout=0)
        assert token is not None
        ports.files.unlock(token)
        assert selected == [paths[0], paths[1], paths[-1]]
        return True

    ports.queue_batch = Mock(side_effect=batch)
    assert advance.advance_queue(team, ports=ports)
    assert ports.files.exists(restart)
    if legacy:
        land.assert_called_once_with(team, paths[-1], ports=ports)
        ports.queue_batch.assert_not_called()
    else:
        land.assert_not_called()
        ports.queue_batch.assert_called_once()


@pytest.mark.parametrize("v55", [True, False])
@pytest.mark.parametrize("command", ["queue-run", "recheck-run"])
def test_unmoved_guard_applies_only_to_legacy_team_and_logs_hourly(team, command, v55, monkeypatch, capsys):
    team.v55 = v55
    ports = queue_ports(team.dir)
    git = Mock(return_value=SimpleNamespace(returncode=1))
    monkeypatch.setattr(migration, "git", git)
    for delta in (0, 3599, 1):
        ports.clock.sleep(delta)
        assert migration.runner_unmoved(ports, team, command) is (not v55)
    assert ports.files.exists(team.dir / f"{command}-not-moved.json") is (not v55)
    assert capsys.readouterr().err.count("run migrate-v54") == (0 if v55 else 2)
    assert git.call_count == (0 if v55 else 3)


def test_lone_member_uses_own_base_for_both_reach_and_check(team, monkeypatch):
    ports = queue_ports()
    rec = {"tree": "/tree", "branch": "wo/A/x", "zone": "A"}
    changed = Mock(return_value=["Cargo.lock"])
    check = Mock(return_value=["A"])
    reach = Mock(return_value=["A", "B"])
    monkeypatch.setattr(merge, "own_base", Mock(return_value="own"))
    monkeypatch.setattr(merge, "changed_files", changed)
    monkeypatch.setattr(merge, "check_integration", check)
    monkeypatch.setattr(merge, "reach", reach)
    assert merge.check_combined_members(team, [(rec, None)], "other", ports=ports) == (["A"], ["A", "B"])
    changed.assert_called_once_with(ports, "/tree", "own")
    check.assert_called_once_with(team, rec, False, files=["Cargo.lock"], base="own", ports=ports)
    reach.assert_called_once_with(ports, team, "/tree", ["Cargo.lock"], base="own")


def test_stage_two_reaches_from_supplied_base(team, monkeypatch):
    ports = queue_ports()
    reach = Mock(return_value=["A"])
    monkeypatch.setattr(steps, "reach", reach)
    monkeypatch.setattr(steps, "compile_steps", Mock(return_value=[]))
    monkeypatch.setattr(steps, "stage2_steps", Mock(return_value=True))
    monkeypatch.setattr(steps, "repo_test_steps", Mock(return_value=[]))
    steps.check_integration(team, {"tree": "/tree"}, False, ["Cargo.lock"], "own", ports=ports)
    reach.assert_called_once_with(ports, team, "/tree", ["Cargo.lock"], base="own")


@pytest.mark.parametrize("check,slot,expected", [
    ("", None, []), (None, None, [("type check", "default")]),
    ("explicit", None, [("type check", "explicit")]),
    ("explicit", [("compile a", "a"), ("compile b", "b")], [("compile a", "a"), ("compile b", "b")]),
])
def test_check_slot_precedence_before_gates(team, check, slot, expected, monkeypatch):
    ports = queue_ports()
    ports.check_slot_steps = Mock(return_value=slot)
    team.c = lambda key, default: {"check": check, "gates": "gate {target}"}[key]
    default = Mock(return_value="default")
    monkeypatch.setattr(plan, "default_check", default)
    assert plan.compile_steps(team, team.dir, ["a", "b"], ports=ports) == expected + [("repo gates", "gate integration")]
    assert ports.check_slot_steps.called == (check != "")
    assert default.called == (check is None and slot is None)


@pytest.mark.parametrize("folder,names,reached,group,expected", [
    pytest.param("tests/integration", ["test_a.py", "test_b.py"], ["tests/integration/test_a.py"], "integration", [
        ("integration tests (tests/integration)", "zone-tool job submit --class land --wait 0 --key 'repo tests/integration test-group=integration only=test_a.py' -- sh -c 'rc=0; python3 -m pytest -q tests/integration/test_a.py || rc=1; exit $rc'")
    ], id="narrowed-key"),
    pytest.param("suite", ["test_a.py", "test_c.py", "sub/test_b.py"], ["suite/test_a.py", "suite/test_c.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit only=test_a.py,test_c.py' -- sh -c 'rc=0; python3 -m pytest -q suite/test_a.py suite/test_c.py || rc=1; exit $rc'")
    ], id="top-reached-drops-unreached-nested"),
    pytest.param("suite", ["test_a.py", "test_c.py", "sub/test_b.py"], ["suite/test_a.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit only=test_a.py' -- sh -c 'rc=0; python3 -m pytest -q suite/test_a.py || rc=1; exit $rc'")
    ], id="narrowed-top-level"),
    pytest.param("tests/integration", ["test_a.py", "test_b.py"], ["tests/integration/test_a.py"], "unit", [], id="narrowed-other-group"),
    pytest.param("suite", ["test_a.py", "integration/test_i.py"], ["suite/test_a.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite/test_a.py || rc=1; exit $rc'")
    ], id="all-reached-group-drops-nested"),
    pytest.param("suite", ["sub/test_b.py"], ["suite/sub/test_b.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit only=sub/test_b.py' -- sh -c 'rc=0; python3 -m pytest -q suite || rc=1; exit $rc'")
    ], id="nested-only-reached"),
    pytest.param("suite", ["test_a.py", "sub/test_b.py"], ["suite/sub/test_b.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit only=sub/test_b.py' -- sh -c 'rc=0; python3 -m pytest -q suite/sub/test_b.py || rc=1; exit $rc'")
    ], id="top-unreached-nested-reached"),
])
def test_narrowed_scripts_have_distinct_record_key(folder, names, reached, group, expected):
    ports = queue_ports(Path("/tree") / folder)
    for name in names:
        ports.files.ensure_folder((Path("/tree") / folder / name).parent)
        ports.files.write_text(Path("/tree") / folder / name, "")
    ports.reaching_tests = lambda *_: reached
    ports.here = Path("/tools")
    got = plan.repo_test_steps("/tree", folder, group, "land", "zone-tool", files=["src/a.py"], ports=ports)
    assert [name for name, _ in got] == [name for name, _ in expected]
    for (_, command), (_, original) in zip(got, expected):
        assert_slot_command(command, ports.here / "codeteam-slot", original, "land")


@pytest.mark.parametrize("selector,files,second", [
    ("rit_", ["src/lib.rs"], "rits"), (None, ["src/lib.rs"], "tests"), ("rit_", [], "tests"),
])
def test_recheck_narrows_callers_only_with_changed_files(selector, files, second, monkeypatch):
    ports = queue_ports()
    ports.zone_steps = partial(zone_steps, find_tool=lambda name: (name, []))
    ports.rit_roots = lambda tree, roots, selector: roots
    monkeypatch.setattr(results, "compile_steps", Mock(return_value=[]))
    monkeypatch.setattr(results, "repo_integration_steps", Mock(return_value=[]))
    monkeypatch.setattr(results, "test_folders", lambda p, t, tree, z, *a: [z + "/tests"])
    monkeypatch.setattr(results, "zone_tests", lambda p, t, tree, z, *a, **kw: [(f"tests {z} ({z}/tests)", z)])
    _, selected = results.recheck_steps(scope_team(selector), Path("/tree"), ["owner", "caller"], files, ports=ports)
    assert [name for name, _ in selected] == ["tests owner (owner/tests)", f"{second} caller (caller/tests)"]


@pytest.mark.parametrize("replace,fixes,expected", [
    (False, ["f2", "slow#2", "f2"], {"fixes": ["f1", "f2"], "slow_fixes": ["slow#1", "slow#2"]}),
    (True, ["f2"], {"fixes": ["f2"]}), (True, ["slow#2"], {"slow_fixes": ["slow#2"]}),
    (True, [], {"fixes": ["f1"], "slow_fixes": ["slow#1"]}),
])
def test_land_replaces_and_tag_extends_both_lists(team, replace, fixes, expected, monkeypatch):
    rec = {"fixes": ["f1"], "slow_fixes": ["slow#1"]}
    monkeypatch.setattr(orders, "check_fix_ids", Mock())
    orders.tag_wo(team, rec, None, fixes, replace, ports=queue_ports())
    assert rec == expected


def test_invalid_tag_leaves_feature_and_fixes_unchanged(team, monkeypatch):
    rec = {"feature": "old", "fixes": ["f1"]}
    monkeypatch.setattr(orders, "check_fix_ids", Mock(side_effect=SystemExit(5)))
    with pytest.raises(SystemExit):
        orders.tag_wo(team, rec, "new", ["f2", "bad"], True, ports=queue_ports())
    assert rec == {"feature": "old", "fixes": ["f1"]}


@pytest.mark.parametrize("count", range(4))
def test_only_two_parent_revert_uses_mainline(count):
    assert revert_args(["p"] * count) == ["revert", *(["-m", "1"] if count == 2 else []), "--no-edit"]


@pytest.mark.parametrize("error", [SystemExit(1), OSError("disk")])
def test_maintenance_isolates_hourly_failures(team, error, monkeypatch, capsys):
    ports = queue_ports()
    ports.clock.sleep(3601)
    for name in ("prune_queue", "features_due_locked", "finish_ended_folders", "remove_finished_v54_trees",
                 "sweep_cache_shells"):
        monkeypatch.setattr(advance, name, Mock())
    monkeypatch.setattr(advance, "clean_idle", Mock(side_effect=error))
    house, clean = advance.queue_maintenance(team, False, 0, 0, ports=ports)
    assert house == clean == ports.clock.now()
    assert f"clean_idle: {type(error).__name__}" in capsys.readouterr().err
    advance.finish_ended_folders.assert_called_once()
    advance.queue_maintenance(team, False, house, clean, ports=ports)
    advance.clean_idle.assert_called_once()


def test_old_verdict_is_not_a_review_and_completion_only_adds_done(team):
    from dan.landing.recheck.journal import mark_recheck_done
    from dan.landing.review.records import review_records

    ports = queue_ports(team.dir / "reviews")
    review = {"stage": 3, "wo": "work", "state": "pending"}
    for name, data in [("cutover", {"commit": "cut"}), ("verdict", {"verdict": "land"}), ("work", review)]:
        ports.files.write_text(team.dir / f"reviews/{name}.json", json.dumps(data))
    assert review_records(team, ports=ports) == {"work": review}
    path = team.dir / "recheck.jsonl"
    ports.files.write_text(path, '{"wo":"work"}\n')
    mark_recheck_done(team, 0, "finished", ports=ports)
    assert json.loads(ports.files.read_text(path)) == {"wo": "work", "done": "finished"}


@pytest.mark.parametrize("level,priority", [(1, 0), (2, 0), (3, 2), ("2", 1), (None, 1)])
def test_queue_priority_reads_one_snapshot_and_honors_land_next(team, monkeypatch, level, priority):
    ports = queue_ports(team.dir / "wo")
    findings = Mock(return_value=[{"id": "fix", "severity": level}, {"id": "minor", "severity": 3}])
    monkeypatch.setattr(entries, "all_findings", findings)
    for name, data in (("bad", "{"), ("list", "[]"), ("fix", '{"fixes":["fix"]}'), ("minor", '{"fixes":["minor"]}')):
        ports.files.write_text(team.wo_file(name), data)
    queued = {Path("0-next"): {"wos": ["minor"]}, Path("1-new"): {"wos": ["missing", "bad", "list"]},
              Path("2-fix"): {"wos": ["bad", "fix"]}, Path("3-minor"): {"wos": ["minor"]}}
    assert list(entries.queue_priorities(team, queued, ports=ports).values()) == [-1, 1, priority, 2]
    findings.assert_called_once_with(team, ports=ports)


@pytest.mark.parametrize("hold", ["restart", "positions", None])
def test_zone_retry_runs_before_lock_only_when_gates_are_open(team, monkeypatch, hold):
    team.v55 = True
    ports = queue_ports(team.dir / "restart", team.dir / "queue")
    if hold == "restart":
        ports.files.write_text(team.dir / "restart/queue-run.json", "{}")
    ports.moves_after_lock = lambda t: nullcontext()
    ports.retry_gates_open = Mock(return_value=not hold)

    def move(t):
        token = ports.files.lock(t.dir / "lock", timeout=0)
        assert token is not None
        ports.files.unlock(token)

    ports.retry_zone_moves = Mock(side_effect=move)
    ports.lane_hold_moved_owed = Mock()
    monkeypatch.setattr(advance, "positions_hold", Mock(return_value=hold == "positions"))
    monkeypatch.setattr(advance, "queue_priorities", Mock(return_value={}))
    assert not advance.advance_queue(team, ports=ports)
    assert ports.retry_zone_moves.called == ports.lane_hold_moved_owed.called == (not hold)


@pytest.mark.parametrize("v55", [True, False])
def test_checkout_notice_names_the_set_and_only_legacy_stage_waits(team, v55):
    from dan.landing.recheck.journal import recheck_checkout_notice

    ports = queue_ports(team.dir)
    team.v55 = v55
    team.m["seats"] = {"orchestrator": "Orc-Dan2x"}
    row = {"wo": "first", "overlapping": ["second"], "M": "1234567890abcdef"}
    ports.files.write_text(team.dir / "recheck.jsonl", json.dumps(row) + "\n")
    result = {"time": "now", "set": ["first", "second"], "error": "checkout failed"}
    assert recheck_checkout_notice(team, row, result, ports=ports)
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Orc-Dan2x", "NOTE") and "first, second" in text
    assert ("Stage 6 waits for it" in text) == (not v55)


@pytest.mark.parametrize("v55,command", [(True, "squash app"), (False, "land <wo>")])
def test_open_recheck_finding_routes_version_specific_fix(team, v55, command):
    from dan.landing.recheck.findings import open_recheck_finding

    team.v55, team.manifest = v55, "<manifest>"
    ports = queue_ports(team.dir / "findings")
    row = {"wo": "first", "overlapping": ["second"], "M": "1234567890abcdef"}
    open_recheck_finding(team, row, {"zone": "app", "feature": "feature"},
                         {"name": "tests", "result": "fail", "tail": ["assertion failed"]}, "now", ports=ports)
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Coordinator-app", "REQUEST")
    assert f"codeteam-land <manifest> {command} --fixes feature#1" in text
