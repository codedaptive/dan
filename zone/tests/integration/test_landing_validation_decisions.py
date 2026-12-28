# codechi:test zit
"""Validation evidence stays tied to the tested commit, tier and migration boundary."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.team import RequestTeam
from dan.failures.read_faults import read_faults
from dan.landing.bisect import probes, search
from dan.landing.positions import guard
from dan.landing.review.findings import load_findings
from dan.landing.validation import history, promotion, reservations, runner, target, tool_fault_notice, validate
from dan.model.errors import JinError
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.testing.landing_folders import folder_case
from dan.testing.validation import validation_inputs


@pytest.fixture
def ports():
    return validation_inputs(error=Mock(), output=Mock())


@pytest.fixture
def team(ports):
    return SimpleNamespace(v55=True, m={}, manifest=Path("demo.toml"), dir=ports.root, repo=ports.root,
                           root=ports.home / "devlop" / "team-demo", integration="integration", landing="landing",
                           lab=False, notify=Mock(), c=lambda k, d: d)


@pytest.mark.parametrize("first,last", [("broken", "broken"), ("unproven", "unproven"),
                                         ("unproven", "pass"), ("broken", "fail")])
def test_unfinished_run_retries_once_and_keeps_final_verdict(team, ports, monkeypatch, first, last):
    run = Mock(side_effect=[dict(result=r, time="now", detail="why") for r in (first, last)])
    monkeypatch.setattr(validate, "check_at", run)
    monkeypatch.setattr(validate, "validation_test_rows", Mock(return_value=[]))
    result = validate._validate_one_row(ports, team, {"local": True}, "C")
    assert run.call_count == 2 and result["result"] == last and result["v54"] is True


@pytest.mark.parametrize("result,notices", [("broken", 1), ("unproven", 1), ("toolchain", 1), ("error", 1),
                                            ("no checks", 0)])
def test_repeated_incomplete_results_recorded_without_duplicate_notices(team, ports, monkeypatch, result, notices):
    row = {"time": "now", "commit": "C", "result": result, "detail": "why", "tests": []}
    monkeypatch.setattr(validate, "_validate_one_row", Mock(return_value=row))
    monkeypatch.setattr(validate, "tell_bob", Mock())
    monkeypatch.setattr(validate, "apply_validation_findings", Mock(side_effect=AssertionError))
    monkeypatch.setattr(validate, "bisect_blame", Mock(side_effect=AssertionError))
    for _ in range(2):
        validate.validate_one(ports, team, {}, "C")
    assert team.notify.call_count == notices
    if result == "no checks":
        validate.tell_bob.assert_not_called()
    path = team.dir / "validation-results.jsonl"
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == [row, row]
    assert history.last_validated([{"commit": "previous", "result": "pass"}, row]) == "previous"


NO_STEP_LINES = ("no step lines: steps = true, but the suite command make validate printed no "
                 "'PASS|FAIL|HUNG <name> (<N> s)' line")


@pytest.mark.parametrize("where", ["new", "old"])
@pytest.mark.parametrize("outcome,log,result,detail,tests,passed,due", [
    pytest.param("pass", "suite started\nok\n", "toolchain", NO_STEP_LINES, [], False, False,
                 id="plain-suite-passes"),
    pytest.param("fail", "suite started\nFAILED\n", "toolchain", NO_STEP_LINES, [], False, False,
                 id="plain-suite-fails"),
    pytest.param("pass", "PASS t (1 s)\n", "pass", None, [{"name": "t", "result": "pass", "seconds": 1.0}], True, False,
                 id="ran-a-test"),
])
def test_validate_one_steps_evidence(team, ports, monkeypatch, where, outcome, log, result, detail, tests, passed, due):
    monkeypatch.setattr(validate, "check_at", Mock(return_value={
        "result": outcome, "time": "2026-12-21T00:00:00+00:00", "seconds": 1,
    }))
    monkeypatch.setattr(validate, "tell_bob", Mock())
    monkeypatch.setattr(validate, "sort_failures", Mock())
    findings, blame = Mock(), Mock()
    monkeypatch.setattr(validate, "apply_validation_findings", findings)
    monkeypatch.setattr(validate, "bisect_blame", blame)
    folder = team.root / "creator" / "land-check-logs" if where == "new" else ports.home / "land-check-logs"
    ports.files.ensure_folder(folder)
    ports.files.write_text(folder / "C.log", log)
    validate.validate_one(ports, team, {"local": True, "steps": True, "suite": "make validate"}, "C")
    rows = history.validation_rows(ports, team)
    assert len(rows) == 1
    assert rows[0]["commit"] == "C"
    assert rows[0]["platform"] == "macos"
    assert rows[0]["result"] == result
    assert rows[0].get("detail") == detail
    assert rows[0]["tests"] == tests
    assert history.stage6_passed(rows, "C") is passed
    assert history.validate_due(rows, "C", ports.clock.now(), 3600) is due
    assert team.notify.call_count == (0 if passed else 1)
    if not passed:
        findings.assert_not_called()
        blame.assert_not_called()


@pytest.mark.parametrize("exit_code", [1, 3])
def test_validate_one_records_jin_exit(team, ports, monkeypatch, exit_code):
    team.m = {"land": {"jin": 2}}
    answer = {"exit": exit_code, "remaining": ["check"], "tests": [], "refusal": None, "findings": [], "feedback": []}
    monkeypatch.setattr(validate, "prove_commit", Mock(return_value=answer))
    validate.validate_one(ports, team, {}, "C")
    row = json.loads(ports.files.read_text(team.dir / "validation-results.jsonl"))
    assert row.get("exit") == exit_code


def test_validate_one_records_failed_jin_proof(team, ports, monkeypatch):
    team.m = {"land": {"jin": 2, "v55": True}}
    answer = {
        "exit": 1, "inventory": 1, "answered": 1, "ran": 0, "remaining": 0,
        "tests": [{"test": "suite::test_failure", "outcome": "fail", "result_id": "result-x",
                   "answered": True, "disputed": False}],
        "refusal": None, "findings": [], "feedback": [],
    }
    monkeypatch.setattr(validate, "prove_commit", Mock(return_value=answer))
    monkeypatch.setattr(validate, "apply_validation_findings", Mock())
    monkeypatch.setattr(validate, "bisect_blame", Mock(return_value=None))
    validate.validate_one(ports, team, {"local": True}, "C")
    rows = [json.loads(line) for line in ports.files.read_text(team.dir / "validation-results.jsonl").splitlines()]
    assert len(rows) == 1
    assert rows[0]["commit"] == "C"
    assert rows[0].get("result") == "fail"
    assert {test["name"]: test["result"] for test in rows[0]["tests"]} == {"suite::test_failure": "fail"}


@pytest.mark.parametrize("result,tail,reason,expected", [
    pytest.param("fail", "...|zone-test: REFUSED (exit 2); record {record}|REFUSED: tail text|...",
                 "REFUSED: record text", "unproven", id="record"),
    pytest.param("fail", "...|zone-test: REFUSED: type-check failed|...",
                 "REFUSED: type-check failed", "unproven", id="no-record"),
    pytest.param("pass", "...|zone-test: REFUSED (exit 2); record {record}|REFUSED: tail text|...",
                 "REFUSED: record text", "unproven", id="pass-summary"),
    pytest.param("pass", "...|REFUSED: type-check failed|...", "", "pass", id="pass-bare"),
])
def test_validate_one_refusal_is_unproven(monkeypatch, result, tail, reason, expected):
    ports = folder_case(home=Path("/home/test"))
    team = RequestTeam(ports)
    team.lab = False
    record = team.dir / "refused.json"
    ports.files.write(record, json.dumps({"result": "REFUSED", "reason": "REFUSED: record text"}))
    check = Mock(return_value={"result": result, "time": "now", "tail": tail.format(record=record)})
    blame, findings = Mock(return_value={}), Mock()
    monkeypatch.setattr(validate, "check_at", check)
    monkeypatch.setattr(validate, "bisect_blame", blame)
    monkeypatch.setattr(validate, "apply_validation_findings", findings)
    row = validate.validate_one(ports, team, {"local": True, "path": team.repo}, "candidate123456")
    assert row["result"] == expected
    recorded = json.loads(ports.files.read_text(team.dir / "validation-results.jsonl"))
    assert recorded["result"] == expected
    check.assert_called_once()
    if expected == "unproven":
        assert reason in row["detail"] and reason in recorded["detail"]
        blame.assert_not_called()
        findings.assert_not_called()
        faults = read_faults(ports.files, fault_log_path(ports.home), 0, float("inf"))
        assert len(faults) == 1 and reason in faults[0].reason
        assert len(team.notifications) == 1
        to, kind, message = team.notifications[0]
        assert (to, kind) == ("creator", "NOTE")
        assert "tool fault at candidate1:" in message and reason in message
        assert "rerun once" not in message


@pytest.mark.parametrize("fault", ["jin-exit-4", "jin-error", "land-check-tail"])
def test_validate_tool_fault_stays_due(monkeypatch, fault):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.notify = Mock()
    ports.proc.programs["tmutil"] = lambda call: (0, Result(0))
    if fault.startswith("jin"):
        team.m = {"land": {"jin": 2}, "env": {}}
        ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
        git, repo = ports.git_history, str(team.repo)
        git.init(repo)
        git.working(repo).files["src"] = b"ok"
        git.stage(repo)
        commit = git.commit(repo, "candidate")
        answer = {"exit": 4, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
                  "tests": [], "refusal": "ting-not-ready", "findings": [], "feedback": []}
        prove = Mock(side_effect=JinError("ting-not-ready")) if fault == "jin-error" else Mock(return_value=answer)
        monkeypatch.setattr(ports.jin, "prove", prove)
    else:
        commit = "C"
        monkeypatch.setattr(validate, "check_at", Mock(return_value={
            "result": "fail", "time": "2026-12-21T00:00:00+00:00",
            "tail": "...\nJin cannot run, for creator: ting-not-ready\n", "detail": "",
        }))
        monkeypatch.setattr(validate, "validation_test_rows", Mock(return_value=[]))
    findings = Mock(side_effect=AssertionError("tool fault filed findings"))
    blame = Mock(side_effect=AssertionError("tool fault started bisect"))
    monkeypatch.setattr(validate, "apply_validation_findings", findings)
    monkeypatch.setattr(validate, "bisect_blame", blame)
    exits = []
    for _ in range(2):
        try:
            validate.validate_one(ports, team, {}, commit)
        except SystemExit as exc:
            exits.append(exc.code)
    assert exits == []
    path = team.dir / "validation-results.jsonl"
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()] if ports.files.exists(path) else []
    rows = [row for row in rows if row.get("commit") == commit]
    assert len(rows) == 1
    assert rows[0]["result"] == "could not run"
    assert "ting-not-ready" in rows[0]["detail"]
    findings.assert_not_called()
    blame.assert_not_called()
    team.notify.assert_called_once()
    assert team.notify.call_args.args[0] == "creator"
    assert "ting-not-ready" in team.notify.call_args.args[2]
    assert history.validate_due(history.validation_rows(ports, team), commit, ports.clock.now(), 3600)


@pytest.mark.parametrize("result,names,confirm,bad,reason", [
    ("pass", set(), False, False, None), ("fail", {"a", "b"}, False, True, None),
    ("hung", {"a"}, True, True, None), ("fail", {"b"}, False, False, None),
    ("fail", {"b"}, True, False, "differently"), ("fail", {"suite"}, False, False, "differently"),
    ("fail", set(), False, False, "nothing named"), ("error", set(), False, False, "could not"),
    ("broken", set(), False, None, None), ("unproven", set(), False, None, None),
])
def test_bisect_requires_matching_named_failure(team, ports, monkeypatch, result, names, confirm, bad, reason):
    monkeypatch.setattr(probes, "bisect_probe", Mock(return_value=({"result": result}, names)))
    actual, why = probes.bisect_step(ports, team, {}, "P", "C", "B", {"a"}, confirm)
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


@pytest.mark.parametrize("refusal", ["adapter-base-refusal: listing crosses folders"], ids=["jin-exit-5"])
def test_bisect_probe_stops_when_jin_cannot_answer(monkeypatch, capsys, refusal):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2}, "env": {}}
    ports.proc.programs["tmutil"] = lambda call: (0, Result(0))
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["src"] = b"ok"
    git.stage(repo)
    commit = git.commit(repo, "candidate")
    prove = Mock(return_value={"exit": 5, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
                               "tests": [], "refusal": refusal, "findings": [], "feedback": []})
    monkeypatch.setattr(ports.jin, "prove", prove)
    with pytest.raises(SystemExit) as stop:
        probes.bisect_probe(ports, team, {}, commit)
    assert stop.value.code == 3
    assert "Jin could not answer: adapter-base-refusal: listing crosses folders" in capsys.readouterr().err
    assert prove.call_count == 1


def test_bisect_probe_tool_fault_is_unproven(monkeypatch):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2}, "env": {}}
    team.notify = Mock()
    ports.proc.programs["tmutil"] = lambda call: (0, Result(0))
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["src"] = b"ok"
    git.stage(repo)
    commit = git.commit(repo, "candidate")
    prove = Mock(return_value={"exit": 4, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
                               "tests": [], "refusal": "ting-not-ready", "findings": [], "feedback": []})
    monkeypatch.setattr(ports.jin, "prove", prove)
    result = None
    try:
        result = probes.bisect_probe(ports, team, {}, commit)
    except SystemExit:
        pass
    assert result is not None
    assert result[0]["result"] == "unproven" and result[1] == set()
    assert prove.call_count == 1
    team.notify.assert_called_once()
    assert team.notify.call_args.args[0] == "creator"
    assert "ting-not-ready" in team.notify.call_args.args[2]


@pytest.mark.parametrize("outcome,expected", [("pass", set()), ("fail", {"x"}), ("unproven", None)])
def test_skipped_base_requires_probe(team, ports, monkeypatch, outcome, expected):
    row = dict(commit="P", skipped=True, result="pass", tests=[])
    monkeypatch.setattr(probes, "validation_rows", Mock(return_value=[row]))
    monkeypatch.setattr(probes, "bisect_probe", Mock(return_value=({"result": outcome}, {"x", "b"})))
    assert probes.bisect_base(ports, team, {}, "P", "C", {"x"}) == expected


@pytest.mark.parametrize("confirm,verdict", [(True, "early"), (False, None), (None, None)])
def test_search_confirms_an_earlier_break_before_blame(team, ports, monkeypatch, confirm, verdict):
    step = Mock(side_effect=[(True, None), (confirm, None)])
    monkeypatch.setattr(search, "bisect_step", step)
    commit, reason = search.bisect_published(ports, team, {}, "P", ["early", "late"], {"x"})
    assert commit == verdict and step.call_args.kwargs["confirm"]
    assert ("flaky" in (reason or "")) == (confirm is False)


def test_shared_publish_preserves_each_land_and_routes_ambiguous_blame_to_owner():
    rows = [dict(commit="batch", landed=c, change_id=c, zone=c.upper()) for c in ("a", "b", "b")]
    assert search._candidates_after(rows, "outside") == ["a", "b"]
    assert search._candidates_after(rows, "a") == ["b"]
    assert search._candidates_after(rows, "batch") == []
    assert search.bisect_answer(rows[:1], "P", "C", "a", None)["zone"] == "A"
    assert search.bisect_answer(rows, "P", "C", None, "shared")["zone"] is None


@pytest.mark.parametrize("v55,opened,passed,base", [
    (False, False, True, set()), (True, True, True, set()), (True, False, False, set()),
    (True, False, True, {"x"}), (True, False, True, None), (True, False, True, set()),
])
def test_blame_skips_existing_failures_and_excludes_base(team, ports, monkeypatch, v55, opened, passed, base):
    team.v55 = v55
    monkeypatch.setattr(search, "open_validation_tests", Mock(return_value=["x"] if opened else []))
    monkeypatch.setattr(search, "published_rows", Mock(return_value=[dict(commit="C", change_id="one", zone="A")]))
    monkeypatch.setattr(search, "_last_pass", Mock(return_value="P" if passed else None))
    monkeypatch.setattr(search, "bisect_base", Mock(return_value=base))
    answer = search.bisect_blame(ports, team, {}, dict(commit="C", result="fail", tests=[dict(name="x", result="fail")]))
    if not passed:
        assert "no passing validation" in answer["bisect"]["reason"]
    elif base:
        assert answer["at_base"]["tests"] == ["x"] and "zone" not in answer
    else:
        assert answer is None


@pytest.mark.parametrize("fault_on", [1, 2], ids=["last-pass", "base-probe"])
def test_validate_bisect_tool_fault_stays_due_without_finding(monkeypatch, fault_on):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2, "v55": True}, "env": {}}
    ports.proc.programs["tmutil"] = lambda call: (0, Result(0))
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["src"] = b"ok"
    git.stage(repo)
    previous = git.commit(repo, "previous")
    git.working(repo).files["src"] = b"bad"
    git.stage(repo)
    candidate = git.commit(repo, "candidate")
    ports.files.write_text(team.dir / "v55-published.jsonl", json.dumps({
        "commit": candidate, "change_id": "one", "zone": "A",
    }) + "\n")
    ports.files.write_text(team.dir / "validation-results.jsonl", json.dumps({
        "commit": previous, "result": "pass", "tests": [], "result_ids": [], "exit": 0,
    }) + "\n")
    previous_proofs = []

    def prove(folder, *, level, base, env):
        if base == previous + "^":
            previous_proofs.append(base)
            if len(previous_proofs) == fault_on:
                raise JinError("ting-not-ready")
            return {"exit": 0, "remaining": 0, "tests": []}
        assert base == candidate + "^"
        return {"exit": 1, "remaining": 0, "findings": [], "tests": [
            {"test": "x", "outcome": "fail", "result_id": "result-x", "answered": True, "disputed": False},
        ]}

    monkeypatch.setattr(ports.jin, "prove", prove)
    validate.validate_one(ports, team, {}, candidate)
    assert len(previous_proofs) == fault_on
    assert load_findings(team, "validation", ports=ports) == []
    assert len(team.notifications) == 1
    assert team.notifications[0][0] == "creator"
    assert "ting-not-ready" in team.notifications[0][2]
    rows = [json.loads(row) for row in ports.files.read_text(team.dir / "validation-results.jsonl").splitlines()]
    assert [row["result"] for row in rows if row.get("commit") == candidate] == ["could not run"]
    assert history.validate_due(history.validation_rows(ports, team), candidate, ports.clock.now(), 3600)


def test_tool_fault_notice_deduplicates_each_reason(team, ports):
    for reason in ("A", "B", "A"):
        tool_fault_notice.tool_fault_notice(ports, team, "C", reason)
    assert team.notify.call_count == 2
    assert [call.args[0] for call in team.notify.call_args_list] == ["creator", "creator"]
    assert "A" in team.notify.call_args_list[0].args[2]
    assert "B" in team.notify.call_args_list[1].args[2]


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


@pytest.mark.parametrize("bad", ["pass", "fail"])
def test_promotion_requires_passing_validation_and_reports_refusal_once(team, ports, monkeypatch, bad):
    team.v55 = False
    stage = Mock(side_effect=target.PromotionRefused("refusal"))
    monkeypatch.setattr(runner, "stage7", stage)
    ports.diagnostic = Mock()
    runner.promote_validated(ports, team, "C", {"commit": "C", "result": bad, "tests": []})
    assert stage.call_count == ports.diagnostic.call_count == int(bad == "pass")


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
