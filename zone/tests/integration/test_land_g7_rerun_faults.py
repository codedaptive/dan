# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.failures.parse_fault_line import parse_fault_line
from dan.integration.serial_results import serial_results
from dan.landing.checks import comparison, g7
from dan.landing.checks.failures import rerun_g7_steps
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE
from dan.landing.landing import holds, verdict
from dan.landing.landing.membership import landing_members
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.testing.landing_folders import folder_case


STEP = "tests land (lib/dan/landing)"
TEST = "tests/unit/test_example.py::test_one"
OTHER = "tests/unit/test_example.py::test_two"


@pytest.fixture
def land_case():
    ports = folder_case(here=Path("/bin"))
    team = RequestTeam(ports)
    team.m = {"land": {"v55": True, "jin": 0, "seed_index": False}, "env": {"TMPDIR": "/tmp"}}
    ports.serial_results = serial_results
    folder = team.root / INTEGRATION_FOLDER
    ports.files.ensure_folder(folder)
    ports.files.ensure_folder(team.dir / "approvals")
    return ports, team, folder


@pytest.mark.parametrize("scenario,log,requested,code,expected", [
    pytest.param("parse", "", [], 0, None, id="preflight-bad-second-command"),
    pytest.param("parse-error", "", [], 0, None, id="preflight-launch-error"),
    pytest.param("launch", "", [], 0, None, id="step-launch-error"),
    pytest.param("broken", "", [], 3, None, id="last-verdict-broken"),
    pytest.param("no-record", "", [], 1, None, id="test-fails-without-record"),
    pytest.param("record", "0.01s call tests/unit/test_example.py::test_one\n", [TEST], 0, ([], set()), id="call-line"),
    pytest.param("record", "0.00s setup tests/unit/test_example.py::test_one\nERROR tests/unit/test_example.py::test_one\n",
                 [TEST], 1, ([{"step": STEP, "check": None, "tests": [TEST]}], set()), id="setup-error"),
    pytest.param("record", "FAILED tests/unit/test_example.py::test_one\n", [TEST], 1,
                 ([{"step": STEP, "check": None, "tests": [TEST]}], set()), id="failed-summary"),
    pytest.param("record", "0.00s setup tests/unit/test_example.py::test_one\n"
                 "0.00s teardown tests/unit/test_example.py::test_one\n", [TEST], 0,
                 ([], {(STEP, TEST)}), id="skipped-on-passing-step"),
    pytest.param("record", "FAILED tests/unit/test_example.py::test_one\n"
                 "0.00s setup tests/unit/test_example.py::test_two\n"
                 "0.00s teardown tests/unit/test_example.py::test_two\n", [TEST, OTHER], 1,
                 ([{"step": STEP, "check": None, "tests": [TEST]}], {(STEP, OTHER)}), id="skipped-beside-failed"),
    pytest.param("record", "0.01s call tests/unit/test_example.py::test_two\n", [TEST], 0, None, id="not-named"),
    pytest.param("missing-record", "", [TEST], 0, None, id="unreadable-record"),
    pytest.param("missing-record", "", [], 1, None, id="failed-missing-record-no-ids"),
    pytest.param("invalid-record", "", [], 1, None, id="failed-invalid-record-no-ids"),
    pytest.param("missing-log", "", [TEST], 0, None, id="unreadable-log"),
    pytest.param("record", "FAILED tests/unit/test_example.py::test_one\n0.01s call tests/unit/test_example.py::test_two\n",
                 [TEST, OTHER], 1, ([{"step": STEP, "check": None, "tests": [TEST]}], set()), id="union-failing-only"),
    pytest.param("record", "", [], 1, ([{"step": STEP, "check": None, "tests": []}], set()), id="failure-whole-step"),
    pytest.param("record", "", [], 0, ([], set()), id="passing-step"),
])
def test_rerun_g7_steps(land_case, scenario, log, requested, code, expected):
    ports, team, folder = land_case
    entries = [{"step": STEP, "check": None, "tests": [test]} for test in requested]
    if not entries:
        entries = [{"step": STEP, "check": None, "tests": []}]
    rec = {"g7": [{"step": STEP, "command": "run-one"}]}
    if scenario == "parse":
        rec["g7"].append({"step": "unit tests (tests/unit)", "command": "bad-command"})
        entries.append({"step": "unit tests (tests/unit)", "check": None, "tests": []})
    calls = []

    def run(invocation):
        calls.append(invocation)
        if invocation.argv[1] == "-n":
            if scenario == "parse-error":
                raise ProcessError("shell unavailable")
            return 0, Result(2 if scenario == "parse" and invocation.argv[-1] == "bad-command" else 0)
        if scenario == "launch":
            raise ProcessError("step unavailable")
        record = folder / "test-record.json"
        if scenario not in ("missing-record", "broken", "no-record"):
            ports.files.write_text(record, "not-json" if scenario == "invalid-record" else json.dumps({"log": "test.log"}))
        if scenario == "record":
            ports.files.write_text(folder / "test.log", log)
        if scenario == "broken":
            text = "zone-test: PASS (exit 0)\nzone-test: BROKEN (exit 3)\n"
        elif scenario == "no-record":
            text = "test command failed\n"
        else:
            text = f"zone-test: {'FAIL' if code else 'PASS'} (exit {code}); record {record}\n"
        return 0, Result(code, text.encode())

    ports.proc.programs["/bin/sh"] = run
    if expected is None:
        with pytest.raises(ToolFault) as stopped:
            rerun_g7_steps(ports, team, folder, rec, entries)
        if requested and scenario in ("record", "missing-record", "missing-log"):
            assert TEST in str(stopped.value)
    else:
        assert rerun_g7_steps(ports, team, folder, rec, entries) == expected
    if scenario in ("parse", "parse-error"):
        assert calls and all(call.argv[1] == "-n" for call in calls)
        assert all(Path(call.cwd) == folder for call in calls)
        if scenario == "parse":
            assert [call.argv[-1] for call in calls] == ["run-one", "bad-command"]


@pytest.mark.parametrize("log", [
    pytest.param("0.00s setup tests/unit/test_example.py::test_one\n"
                 "0.00s teardown tests/unit/test_example.py::test_one\n", id="skipped-on-base"),
])
def test_base_run_excludes_skipped(land_case, monkeypatch, log):
    ports, team, folder = land_case
    record = folder / "record.json"
    ports.files.write_text(record, json.dumps({"result": "PASS", "log": "run.log"}))
    ports.files.write_text(folder / "run.log", log)
    ports.proc.programs["/bin/sh"] = lambda invocation: (
        0, Result(0, b"" if invocation.argv[1] == "-n" else
                  f"zone-test: PASS (exit 0); record {record}\n".encode()))
    reset = Mock()
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", reset)
    entry = {"step": STEP, "check": None, "tests": [TEST]}
    rec = {"change_id": "A", "g7": [{"step": STEP, "command": "run-one"}], "g7_failures": [entry]}
    assert comparison.base_run(ports, team, rec, folder) == ([], True)
    reset.assert_called_once_with(ports, team, rec, folder)


@pytest.mark.parametrize("scenario", [pytest.param("fault", id="trial-fault"),
                                      pytest.param("skipped", id="trial-skipped")])
def test_one_out_resets_trial_on_fault(land_case, monkeypatch, scenario):
    ports, team, folder = land_case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["source"] = b"base"
    git.stage(repo)
    base = git.commit(repo, "base")
    git.working(repo).files["source"] = b"changed"
    git.stage(repo)
    tip = git.commit(repo, "trial")
    members = [{"change_id": "A", "zone": "land", "commit": "a"},
               {"change_id": "B", "zone": "other", "commit": "b"}]
    landed = {"base": base, "position": tip, "change_id": "B"}
    approval = team.dir / "approvals" / "a.json"
    other_approval = team.dir / "approvals" / "b.json"
    team.save_record(approval, {"commit_id": "a", "zone": "land"})
    team.save_record(other_approval, {"commit_id": "b", "zone": "other"})
    reset = Mock()
    land = Mock(return_value=(folder, landed))
    monkeypatch.setattr(comparison.landing_assemble, "land_batch", land)
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", reset)
    rec = {"batch": members, "g7": [{"step": STEP, "command": "run-one"}]}
    if scenario == "fault":
        ports.proc.programs["/bin/sh"] = lambda invocation: (0, Result(2))
        entries = [{"step": STEP, "check": None, "tests": []}]
        with pytest.raises(ToolFault):
            comparison._one_out(ports, team, rec, folder, "land-verdict", entries, [[members[0]]])
        reset.assert_called_once_with(ports, team, landed, folder)
    else:
        record = folder / "record.json"
        ports.files.write_text(record, json.dumps({"result": "PASS", "log": "run.log"}))
        ports.files.write_text(folder / "run.log", "0.00s setup tests/unit/test_example.py::test_one\n"
                               "0.00s teardown tests/unit/test_example.py::test_one\n")
        ports.proc.programs["/bin/sh"] = lambda invocation: (
            0, Result(0, b"" if invocation.argv[1] == "-n" else
                      f"zone-test: PASS (exit 0); record {record}\n".encode()))
        entries = [{"step": STEP, "check": None, "tests": [TEST]}]
        runs = comparison._one_out(ports, team, rec, folder, "land-verdict", entries,
                                   [[members[0]], [members[1]]])
        assert runs is not None and len(runs) == 2
        assert "A" in runs[0] and "B" in runs[1]
        assert land.call_count == 2
        assert reset.call_count == 2
        assert all(call.args == (ports, team, landed, folder) for call in reset.call_args_list)
    assert ports.files.exists(approval) and ports.files.exists(other_approval)
    assert not team.notifications
    assert holds.squash_holds(ports, team) == {}


@pytest.mark.parametrize("output,is_fault", [
    pytest.param("zone-test: BROKEN (exit 3)\n", True, id="broken"),
    pytest.param("failed without record\n", True, id="missing-record"),
    pytest.param("zone-test: FAIL (exit 1); record /team/missing.json\n", True, id="unreadable-record"),
    pytest.param("zone-test: FAIL (exit 1); record /team/invalid.json\n", True, id="invalid-record"),
    pytest.param("zone-test: FAIL (exit 1); record /team/record.json\n", False, id="plain-fail"),
])
def test_g7_run_records_fault(land_case, output, is_fault):
    ports, team, folder = land_case
    path = team.dir / LANDING_FILE
    team.save_record(path, {"time": "2026-01-01T00:00:00", "position": "0123456789abcdef",
                            "g7": [{"step": STEP, "command": "run-one"}]})
    ports.files.write_text(team.root / "invalid.json", "not-json")
    ports.files.write_text(team.root / "record.json", json.dumps({"result": "FAIL", "log": "test.log"}))
    ports.files.write_text(team.root / "test.log", "FAILED tests/unit/test_example.py::test_one\n")
    ports.proc.programs["/bin/sh"] = lambda invocation: (120, Result(1, output.encode()))
    with pytest.raises(SystemExit) as stopped:
        g7.cmd_g7_run(ports, team, None)
    assert stopped.value.code == 3
    failures = json.loads(ports.files.read_text(path))["g7_failures"]
    assert len(failures) == 1 and failures[0]["step"] == STEP
    if is_fault:
        assert isinstance(failures[0].get("fault"), str) and failures[0]["fault"]
        shared = fault_log_path(ports.files.expanduser("~", strict=True))
        assert ports.files.exists(shared)
        lines = ports.files.read_text(shared).splitlines()
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None and fault.tool == "codeteam-land"
        assert fault.reason == f"G7 step {STEP}: {failures[0]['fault']}"
        assert fault.minutes_lost == 2.0
        notes = [text for to, kind, text in team.notifications if to == "creator" and kind == "NOTE"]
        assert len(notes) == 1 and "0123456789" in notes[0] and fault.reason in notes[0]
    else:
        assert "fault" not in failures[0]


@pytest.mark.parametrize("kind", [pytest.param("rerun", id="base-rerun"),
                                  pytest.param("recorded", id="recorded-fault"),
                                  pytest.param("pass", id="pass-recorded-fault")])
def test_land_verdict_fault_preserves_landing(land_case, kind):
    ports, team, folder = land_case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["source"] = b"base"
    git.stage(repo)
    base = git.commit(repo, "base")
    git.working(repo).files["source"] = b"landed"
    git.stage(repo)
    position = git.commit(repo, "landed")
    git.add_worktree(repo, str(folder), position, branch=team.integration)
    git.reset(repo, base)
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, git.resolve(repo, invocation.argv[-1]).encode()))
    ports.landing_members = landing_members
    ports.files.ensure_folder(team.repo / ".git")
    ports.files.write_text(team.dir / "ccwuji-setup.json", "{}")
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/integration": position}})
    team.save_record(team.dir / "approvals" / "a.json", {"commit_id": "a", "zone": "land"})
    ports.history.reset_integration = Mock(side_effect=lambda where, branch, origin: (git.reset(str(where), origin), origin)[1])
    ports.history.publish = Mock()
    entry = {"step": STEP, "check": None, "tests": []}
    if kind in ("recorded", "pass"):
        entry["fault"] = "runner broken"
    rec = {"time": "2026-01-01T00:00:00", "batch": [{"change_id": "A", "zone": "land", "commit": "a"}],
           "base": base, "position": position, "changed": [],
           "g7": [{"step": STEP, "command": "run-one"}], "g7_failures": [entry]}
    path = team.dir / LANDING_FILE
    team.save_record(path, rec)
    if kind == "recorded":
        ports.proc.programs["/bin/sh"] = lambda invocation: (120, Result(3, b"zone-test: BROKEN (exit 3)\n"))
        with pytest.raises(SystemExit) as stopped:
            g7.cmd_g7_run(ports, team, None)
        assert stopped.value.code == 3
        saved = json.loads(ports.files.read_text(path))
        reason = f"G7 step {STEP}: {saved['g7_failures'][0]['fault']}"
        shared = fault_log_path(ports.files.expanduser("~", strict=True))
        assert ports.files.exists(shared)
        lines = ports.files.read_text(shared).splitlines()
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None and fault.tool == "codeteam-land" and fault.reason == reason
        assert fault.minutes_lost == 2.0
        notes = [text for to, type_, text in team.notifications if to == "creator" and type_ == "NOTE"]
        assert len(notes) == 1 and position[:10] in notes[0] and reason in notes[0]
    original = ports.files.read_text(path)
    calls = []

    def run(invocation):
        calls.append(invocation)
        return 0, Result(2)

    ports.proc.programs["/bin/sh"] = run
    for _ in range(2):
        with pytest.raises(SystemExit) as stopped:
            verdict.cmd_land_verdict(ports, team, SimpleNamespace(
                change=None, verdict="pass" if kind == "pass" else "fail", failure=["failure"]))
        assert stopped.value.code == 5
        assert ports.files.read_text(path) == original
        assert git.resolve(str(folder)) == position
    if kind != "pass":
        notes = [text for to, kind_, text in team.notifications if to == "creator" and kind_ == "NOTE"]
        assert len(notes) == 1 and position[:10] in notes[0]
        assert "G7" in notes[0]
        if kind == "rerun":
            assert "G7 rerun" in notes[0]
        rows = ports.files.read_text(team.dir / "validation-tool-faults.jsonl").splitlines()
        assert len(rows) == 1 and json.loads(rows[0])["commit"] == position
        shared = fault_log_path(ports.files.expanduser("~", strict=True))
        assert ports.files.exists(shared)
        lines = ports.files.read_text(shared).splitlines()
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None and fault.tool == "codeteam-land" and "G7" in fault.reason
    assert not [n for n in team.notifications if n[1] == "REQUEST"]
    assert holds.squash_holds(ports, team) == {}
    assert ports.files.exists(team.dir / "approvals" / "a.json")
    ports.history.publish.assert_not_called()
    if kind in ("recorded", "pass"):
        assert not calls and not ports.history.reset_integration.called
    else:
        assert ports.history.reset_integration.call_args_list[-1].args == (folder, team.integration, position)
        positions = json.loads(ports.files.read_text(team.dir / POSITIONS_FILE))
        assert positions["refs"][f"refs/heads/{team.integration}"] == position
        assert positions["by"] == "land-verdict"
