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
from dan.landing.queue.submit import cmd_land
from dan.landing.recheck import advance, results
from dan.landing.recheck.commands import cmd_land_one, revert_args
from dan.landing.review import orders
from dan.testing.landing_queue import queue_ports
from dan.testing.landing_folders import scope_team
from tests.unit.landing_cases import finished  # noqa: F401


@pytest.fixture
def team():
    root = Path("/team")
    return SimpleNamespace(m={}, dir=root, lab=False, v55=False, repo=root, landing="landing", integration="integration",
                           c=lambda key, default: default, notify=Mock(), log=Mock(),
                           wo_file=lambda name: root / "wo" / f"{name}.json")


@pytest.mark.parametrize("command", [pytest.param(cmd_land, id="land"), pytest.param(cmd_land_one, id="land-one")])
@pytest.mark.parametrize("v55,lab,branch_exists", [
    pytest.param(True, False, False, id="v55-no-landing"),
    pytest.param(False, True, False, id="lab"),
    pytest.param(False, False, True, id="landing-branch"),
])
def test_legacy_land_commands_refuse_before_work(team, capsys, command, v55, lab, branch_exists):
    team.v55, team.lab = v55, lab
    ports = queue_ports(team.dir)
    ports.files = Mock(wraps=ports.files)
    ports.proc.run = Mock(return_value=SimpleNamespace(returncode=0 if branch_exists else 1, stdout=b"", stderr=b""))
    ports.land_one = Mock(return_value=0)
    args = SimpleNamespace(wo="one", untested=True, with_=[])

    with pytest.raises(SystemExit) as exc:
        command(team, args, ports=ports)

    assert exc.value.code == 5
    stderr = capsys.readouterr().err
    assert "codeteam-land <manifest> squash <zone>" in stderr
    assert "migrate-v54" not in stderr
    ports.proc.run.assert_not_called()
    assert ports.files.mock_calls == []
    ports.land_one.assert_not_called()
    team.notify.assert_not_called()
    team.log.assert_not_called()


@pytest.mark.parametrize("key", ["wo", "tip", "base", "zones", "review"])
def test_every_stage_field_required(key):
    entry = dict(wo="one", tip="tip", base="base", zones=[], review="land")
    assert entries.entry_current(entry)
    del entry[key]
    assert not entries.entry_current(entry)


@pytest.mark.parametrize("broken_notice", [False, True])
def test_prune_keeps_current_groups_unchecked_and_discards_landed(team, broken_notice):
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


def test_narrowed_scripts_have_distinct_record_key():
    folder = Path("/tree/tests/integration")
    ports = queue_ports(folder)
    for name in ("test_a.py", "test_b.py"):
        ports.files.write_text(folder / name, "")
    ports.reaching_tests = lambda *_: ["tests/integration/test_a.py"]
    selected = plan.repo_integration_steps("/tree", "tests/integration", "land", "zone-tool",
                                           files=["src/a.py"], ports=ports)
    assert len(selected) == 1
    key, command = selected[0]
    assert key == "integration tests (tests/integration)" and "only=test_a.py" in command and "tests/integration/test_a.py" in command and "test_b.py" not in command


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
    monkeypatch.setattr(results, "zone_integration_steps", lambda p, t, tree, z, *a, **kw: [(f"tests {z} ({z}/tests)", z)])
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


@pytest.mark.parametrize("age,called", [(None, True), (23 * 3600, False), (25 * 3600, True)],
                         ids=["missing", "23-hours", "25-hours"])
def test_maintenance_daily_idle_sweep(team, monkeypatch, age, called):
    ports = queue_ports(team.dir)
    ports.clock.sleep(100000)
    if age is not None:
        ports.files.write_text(team.dir / "folder-sweep.json", json.dumps({"time": ports.clock.now() - age}))
    for name in ("prune_queue", "features_due_locked", "clean_idle", "finish_ended_folders",
                 "remove_finished_v54_trees", "sweep_cache_shells"):
        monkeypatch.setattr(advance, name, Mock())
    sweep = Mock()
    monkeypatch.setattr(advance, "sweep_idle_folders", sweep, raising=False)

    advance.queue_maintenance(team, False, 0, 0, ports=ports)

    if called:
        sweep.assert_called_once_with(team, ports=ports)
    else:
        sweep.assert_not_called()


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


@pytest.mark.parametrize("v55,held", [(True, False), (False, False), pytest.param(True, True, id="held-past-deadline")])
def test_checkout_notice_names_the_set_and_only_legacy_stage_waits(team, v55, held):
    from dan.landing.landing.workspace import Lock
    from dan.landing.recheck.journal import recheck_checkout_notice

    ports = queue_ports(team.dir)
    team.v55 = v55
    row = {"wo": "first", "overlapping": ["second"], "M": "1234567890abcdef"}
    path = team.dir / "recheck.jsonl"
    record = json.dumps(row) + "\n"
    ports.files.write_text(path, record)
    result = {"time": "now", "set": ["first", "second"], "error": "checkout failed"}
    if held:
        team.m = {"land": {"lock_wait_deadline_s": 5}}
        holder = Lock(ports, team)
        holder.__enter__()
        ports.clock.call_later(6, lambda: holder.__exit__(None, None, None))
        assert recheck_checkout_notice(team, row, result, ports=ports) is False
        assert ports.files.read_bytes(path) == record.encode()
        team.notify.assert_not_called()
    else:
        assert recheck_checkout_notice(team, row, result, ports=ports)
        recipient, kind, text = team.notify.call_args.args
        assert (recipient, kind) == ("orc", "NOTE") and "first, second" in text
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
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert f"codeteam-land <manifest> {command} --fixes feature#1" in text
