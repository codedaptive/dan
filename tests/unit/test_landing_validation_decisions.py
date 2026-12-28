# codechi:test zit
"""Validation evidence stays tied to the tested commit and tier."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.bisect import probes, search
from dan.landing.positions import guard
from dan.landing.validation import history, reservations, validate
from dan.testing.validation import validation_inputs


@pytest.fixture
def ports():
    return validation_inputs(error=Mock(), output=Mock())


@pytest.fixture
def team(ports):
    return SimpleNamespace(m={}, manifest=Path("demo.toml"), dir=ports.root, repo=ports.root,
                           integration="integration", landing="landing", lab=False, notify=Mock(), c=lambda k, d: d)


@pytest.mark.parametrize("first,last", [("broken", "broken"), ("unproven", "unproven"),
                                         ("unproven", "pass"), ("broken", "fail")])
def test_unfinished_run_retries_once_and_keeps_final_verdict(team, ports, monkeypatch, first, last):
    run = Mock(side_effect=[dict(result=r, time="now", detail="why") for r in (first, last)])
    monkeypatch.setattr(validate, "check_at", run)
    monkeypatch.setattr(validate, "validation_test_rows", Mock(return_value=[]))
    result = validate._validate_one_row(ports, team, {"local": True}, "C")
    assert run.call_count == 2 and result["result"] == last


@pytest.mark.parametrize("result", ["broken", "unproven", "toolchain", "error"])
def test_repeated_incomplete_results_recorded_without_duplicate_notices(team, ports, monkeypatch, result):
    team.m["seats"] = {"orchestrator": "Orc-Dan2x"}
    row = {"time": "now", "commit": "C", "result": result, "detail": "why", "tests": []}
    monkeypatch.setattr(validate, "_validate_one_row", Mock(return_value=row))
    monkeypatch.setattr(validate, "tell_bob", Mock())
    monkeypatch.setattr(validate, "apply_validation_findings", Mock(side_effect=AssertionError))
    monkeypatch.setattr(validate, "bisect_blame", Mock(side_effect=AssertionError))
    for _ in range(2):
        validate.validate_one(ports, team, {}, "C")
    assert team.notify.call_count == 1
    if result in ("error", "toolchain"):
        assert team.notify.call_args.args[:2] == ("Orc-Dan2x", "NOTE")
    path = team.dir / "validation-results.jsonl"
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == [row, row]
    assert history.last_validated([{"commit": "previous", "result": "pass"}, row]) == "previous"


@pytest.mark.parametrize('stdout,stderr,rc,expected,timing', [
    ('', 'ccdan slot: unavailable\n', 7, 'queue fault', {}),
    ('', 'ccdan land slot: started 103\nccdan slot: ARGV started and was stopped by the runner\'s reap\n',
     7, 'queue fault', {'slot_stopped': True}),
    ('{"result":"error","detail":"not run"}\n',
     'ccdan land slot: submitted 100\nccdan land slot: started 103\nccdan land slot: finished 108\n',
     0, 'error', {'queued': 3, 'ran': 5}),
], ids=['queue-fault', 'stopped', 'timing'])
def test_validate_one_records_slot_result(team, ports, stdout, stderr, rc, expected, timing):
    from dan.landing.validation.remote_check import REMOTE_CHECK
    from dan.model.process import Result

    ports.here, ports.env = Path('/checkout/bin'), {}
    team.root, team.cfg, team.zones = ports.root, {}, {}
    team.m = {'env': {'TMPDIR': '/checkout/tmp'}}
    team.c = lambda key, default: 'true' if key == 'bob_notify' else default
    clone = ports.root / 'clone'
    ports.files.ensure_folder(clone / '.git')
    ports.files.write_text(clone / '.git/land-check', REMOTE_CHECK)
    ports.proc.programs['git'] = lambda invocation: (0, Result(0))
    ports.proc.programs['sh'] = lambda invocation: (0, Result(0, b'fingerprint'))
    ports.proc.programs['/bin/sh'] = lambda invocation: (0, Result(rc, stdout.encode(), stderr.encode()))
    tier = {'local': True, 'path': str(clone), 'suite': 'test'}
    result = validate.validate_one(ports, team, tier, 'C')
    row = json.loads(ports.files.read_text(team.dir / 'validation-results.jsonl'))
    assert row == result
    assert row['result'] == expected
    assert row['detail'] == (stderr.strip().splitlines()[-1] if expected == 'queue fault' else 'not run')
    if 'slot_stopped' not in timing:
        assert 'slot_stopped' not in row
    for key, value in timing.items():
        assert row[key] == value
    team.notify.assert_called_once()
    assert team.notify.call_args.args[:2] == ('Orchestrator', 'NOTE')
    assert row['detail'] in team.notify.call_args.args[2]
    assert not ports.files.exists(team.dir / 'findings')


@pytest.mark.parametrize("result,names,target,mode,jin,bad,reason", [
    ("pass", set(), {"a"}, "fail", 0, False, None),
    ("fail", {"a", "b"}, {"a"}, "fail", 0, True, None),
    ("hung", {"a"}, {"a"}, "hung", 0, True, None),
    ("fail", {"a"}, {"a"}, "hung", 0, False, "fails differently"),
    ("hung", {"a"}, {"a"}, "fail", 0, False, "fails differently"),
    ("fail", {"b"}, {"a"}, "fail", 0, False, "fails differently"),
    ("fail", {"a"}, {"a", "b"}, "fail", 0, False, "fails differently"),
    ("fail", {"suite"}, {"a"}, "fail", 0, False, "fails differently"),
    ("fail", {"suite"}, {"suite"}, "fail", 0, False, "fails differently"),
    ("hung", {"suite"}, {"suite"}, "hung", 0, False, "fails differently"),
    ("fail", set(), {"a"}, "fail", 0, False, "fails differently"),
    ("fail", {"b"}, {"a"}, "fail", 2, False, "fails differently"),
    ("error", set(), {"a"}, "fail", 0, False, "could not be validated"),
    ("toolchain", set(), {"a"}, "fail", 0, False, "could not be validated"),
    ("queue fault", set(), {"a"}, "fail", 0, False, "could not be validated"),
    ("no checks", set(), {"a"}, "fail", 0, False, "could not be validated"),
    ("broken", set(), {"a"}, "fail", 0, None, None),
    ("unproven", set(), {"a"}, "fail", 0, None, None),
])
def test_bisect_requires_matching_named_failure(team, ports, monkeypatch, result, names, target, mode, jin, bad, reason):
    team.m = {"land": {"jin": jin}}
    monkeypatch.setattr(probes, "bisect_probe", Mock(return_value=({"result": result}, names)))
    actual, why = probes.bisect_step(ports, team, {}, "P", "C", "B", target, mode)
    assert actual is bad
    assert why is None if reason is None else reason in why
    assert not ports.files.exists(team.dir / "validation-results.jsonl")


@pytest.mark.parametrize("last", ["unproven", "broken", "fail", "pass"])
def test_probe_uses_rerun_log_and_excludes_load_failures(team, ports, monkeypatch, last):
    check = Mock(side_effect=[{"result": "broken"}, {"result": last}])
    read = Mock(return_value=[{"name": "x", "result": last}])
    monkeypatch.setattr(probes, "check_at", check)
    monkeypatch.setattr(probes, "validation_test_rows", read)

    def sort(p, t, a, commit, row):
        row["result"] = "pass"
        row["tests"][0]["result"] = "load"

    monkeypatch.setattr(probes, "sort_failures", sort)
    result, names = probes.bisect_probe(ports, team, {"local": True}, "B")
    assert not names and result["result"] == ("pass" if last == "fail" else last)
    assert check.call_count == 2 and check.call_args.kwargs["log"] == read.call_args.args[3] == "B-rerun"
    assert team.notify.called == (last in ("unproven", "broken"))


@pytest.mark.parametrize("outcome,names,target,jin,expected", [
    ("pass", {"x", "b"}, {"x"}, 0, set()),
    ("fail", {"x", "b"}, {"x"}, 0, {"x"}),
    ("unproven", {"x", "b"}, {"x"}, 0, None),
    ("error", {"x", "b"}, {"x"}, 0, None),
    ("toolchain", {"x", "b"}, {"x"}, 0, None),
    ("queue fault", {"x", "b"}, {"x"}, 0, None),
    ("fail", {"y"}, {"x"}, 0, None),
    ("hung", {"y"}, {"x"}, 0, None),
    ("fail", {"suite"}, {"suite"}, 0, None),
    ("fail", {"x", "y"}, {"x", "z"}, 0, {"x"}),
    ("fail", {"y"}, {"x"}, 2, None),
])
def test_skipped_base_requires_probe(team, ports, monkeypatch, outcome, names, target, jin, expected):
    team.m = {"land": {"jin": jin}}
    row = dict(commit="P", skipped=True, result="pass", tests=[])
    monkeypatch.setattr(probes, "validation_rows", Mock(return_value=[row]))
    monkeypatch.setattr(probes, "bisect_probe", Mock(return_value=({"result": outcome}, names)))
    assert probes.bisect_base(ports, team, {}, "P", "C", target) == expected


@pytest.mark.parametrize("mode", ["fail", "hung"])
@pytest.mark.parametrize("commits,results,answer,probed", [
    (["early", "late"], [(True, None), (True, None)], ("early", None), ["early", "early"]),
    (["early", "late"], [(True, None), (False, None)], (None, "early passed when run again: flaky"), ["early", "early"]),
    (["early", "late"], [(True, None), (None, None)], (None, None), ["early", "early"]),
    (["early", "late"], [(False, None)], ("late", None), ["early"]),
    (["early", "mid", "late"], [(False, None), (False, None)], ("late", None), ["early", "mid"]),
])
def test_search_confirms_an_earlier_break_before_blame(team, ports, monkeypatch, mode, commits, results, answer, probed):
    step = Mock(side_effect=results)
    monkeypatch.setattr(search, "bisect_step", step)
    assert search.bisect_published(ports, team, {}, "P", commits, {"x"}, mode) == answer
    assert [call.args[5:] for call in step.call_args_list] == [(commit, {"x"}, mode) for commit in probed]
    assert all(not call.kwargs for call in step.call_args_list)


def test_shared_publish_preserves_each_land_and_routes_ambiguous_blame_to_owner():
    rows = [dict(commit="batch", landed=c, change_id=c, zone=c.upper()) for c in ("a", "b", "b")]
    assert search._candidates_after(rows, "a") == ["b"]
    assert search._candidates_after(rows, "batch") == []
    assert search.bisect_answer(rows[:1], "P", "C", "a", None)["zone"] == "A"
    assert search.bisect_answer(rows, "P", "C", None, "shared")["zone"] is None


@pytest.mark.parametrize("opened,passed,base", [
    (True, True, set()), (False, False, set()), (False, True, {"x"}), (False, True, None), (False, True, set()),
])
def test_blame_skips_existing_failures_and_excludes_base(team, ports, monkeypatch, opened, passed, base):
    monkeypatch.setattr(search, "open_validation_tests", Mock(return_value=["x"] if opened else []))
    monkeypatch.setattr(search, "published_rows", Mock(return_value=[
        dict(commit="P", change_id="base", zone="A"), dict(commit="C", change_id="one", zone="A"),
    ]))
    monkeypatch.setattr(search, "_last_pass", Mock(return_value="P" if passed else None))
    monkeypatch.setattr(search, "bisect_base", Mock(return_value=base))
    answer = search.bisect_blame(ports, team, {}, dict(commit="C", result="fail", tests=[dict(name="x", result="fail")]))
    if not passed:
        assert "no passing validation" in answer["bisect"]["reason"]
    elif base:
        assert answer["at_base"]["tests"] == ["x"] and "zone" not in answer
    else:
        assert answer is None


def test_bisect_blame_with_base_absent_from_publications(team, ports, monkeypatch):
    base = "missing-base-12345"
    rows = [dict(commit=c, landed=c, change_id=c, zone=c) for c in ("A", "B", "C")]
    ports.files.write_text(team.dir / "v55-published.jsonl", "".join(json.dumps(row) + "\n" for row in rows))
    ports.files.write_text(team.dir / "validation-results.jsonl", json.dumps(
        dict(commit=base, result="pass", tests=[dict(name="x", result="pass")])
    ) + "\n")
    step = Mock(return_value=(True, None))
    monkeypatch.setattr(search, "bisect_step", step)
    answer = search.bisect_blame(ports, team, {}, dict(
        commit="C", result="fail", tests=[dict(name="x", result="fail")]
    ))
    assert answer["bisect"]["breaking"] is None
    assert base[:10] in answer["bisect"]["reason"]
    assert answer["zone"] == "C"
    step.assert_not_called()


@pytest.mark.parametrize("bad", ["{", "null", "[]", '{"refs": []}', '{"refs": {"main": 1}}'])
def test_malformed_guard_record_is_preserved_and_stops_once(ports, team, monkeypatch, bad):
    path = team.dir / guard.POSITIONS_FILE
    ports.files.write_text(path, bad)
    current = {"refs/heads/main": "tip"}
    monkeypatch.setattr(guard, "current_positions", Mock(return_value=current))
    guard.record_positions(ports, team, current, "land")
    assert ports.files.read_text(path) == bad
    assert guard.positions_hold(ports, team) and guard.positions_hold(ports, team)
    team.notify.assert_called_once()


def test_guard_records_only_guarded_moves_and_preserves_other_ref(team, ports, monkeypatch):
    current = {"refs/heads/main": "old", "refs/heads/integration": "initial"}
    monkeypatch.setattr(guard, "current_positions", Mock(return_value=current))
    guard.record_positions(ports, team, {"refs/heads/main": "new", "other": "ignored"}, "promote")
    path = team.dir / guard.POSITIONS_FILE
    assert guard.recorded_positions(ports, path) == current | {"refs/heads/main": "new"}
    guard.record_positions(ports, team, {"refs/heads/integration": "synced"}, "sync")
    assert guard.recorded_positions(ports, path) == {"refs/heads/main": "new", "refs/heads/integration": "synced"}
    team.integration = "main"
    assert guard.v55_refs(team) == ["refs/heads/main"]


def test_reservation_rejects_excess_minutes_or_foreign_release(team, ports):
    store = Mock()
    ports.reservations = Mock(return_value=store)
    store.take.side_effect = ValueError("over cap")
    store.release.return_value = False
    args = SimpleNamespace(host="remote", minutes=999, reason="test")
    for command in (reservations.cmd_host_reserve, reservations.cmd_host_release):
        with pytest.raises(SystemExit) as error:
            command(ports, team, args)
        assert error.value.code == 5
    store.take.assert_called_once_with("remote", 999, "demo", "test", ports.clock.now())
    store.release.assert_called_once_with("remote", "demo", ports.clock.now())
