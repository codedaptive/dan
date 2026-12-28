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


@pytest.fixture
def land_case():
    ports = folder_case(here=Path("/bin"))
    team = RequestTeam(ports)
    team.m = {"land": {"enabled": True, "jin": 0, "seed_index": False}, "env": {"TMPDIR": "/tmp"}}
    ports.serial_results = serial_results
    folder = team.root / INTEGRATION_FOLDER
    ports.files.ensure_folder(folder)
    ports.files.ensure_folder(team.dir / "approvals")
    return ports, team, folder


@pytest.mark.parametrize("scenario,reason,code,expected", [
    pytest.param("parse", "does not parse", 0, None, id="preflight-bad-second-command"),
    pytest.param("parse-error", "could not start", 0, None, id="preflight-launch-error"),
    pytest.param("launch", "could not start", 0, None, id="step-launch-error"),
    pytest.param("broken", "zone-test: BROKEN", 3, None, id="last-verdict-broken"),
    pytest.param("no-record", "named no record", 1, None, id="test-fails-without-record"),
    pytest.param("queue-fault", ": queue fault: ccdan slot: queue down; ARGV did not start$", 7, None,
                 id="queue-fault-names-the-slot-line"),
    pytest.param("queue-stopped", ": queue fault, started and stopped: ccdan slot: ARGV started and was stopped", 7,
                 None, id="queue-fault-after-start"),
    pytest.param("missing-record", "cannot be read", 1, None, id="failed-missing-record"),
    pytest.param("invalid-record", "cannot be read", 1, None, id="failed-invalid-record"),
    pytest.param("record", None, 1, [{"step": STEP, "check": None, "tests": []}], id="failure-whole-step"),
    pytest.param("record", None, 0, [], id="passing-step"),
])
def test_rerun_g7_steps(land_case, scenario, reason, code, expected):
    ports, team, folder = land_case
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
        if scenario not in ("missing-record", "broken", "no-record", "queue-fault", "queue-stopped"):
            ports.files.write_text(record, "not-json" if scenario == "invalid-record" else "{}")
        if scenario == "broken":
            text = "zone-test: PASS (exit 0)\nzone-test: BROKEN (exit 3)\n"
        elif scenario == "no-record":
            text = "test command failed\n"
        elif scenario == "queue-fault":
            text = "ccdan slot: queue down; ARGV did not start\n"
        elif scenario == "queue-stopped":
            text = ("ccdan land slot: submitted 100\nccdan land slot: started 103\n"
                    "ccdan slot: ARGV started and was stopped by the queue (job broken)\n")
        else:
            text = f"zone-test: {'FAIL' if code else 'PASS'} (exit {code}); record {record}\n"
        return 0, Result(code, text.encode())

    ports.proc.programs["/bin/sh"] = run
    if reason is not None:
        with pytest.raises(ToolFault, match=reason):
            rerun_g7_steps(ports, team, folder, rec, entries)
    else:
        assert rerun_g7_steps(ports, team, folder, rec, entries) == expected
    if scenario in ("parse", "parse-error"):
        assert calls and all(call.argv[1] == "-n" for call in calls)
        assert all(Path(call.cwd) == folder for call in calls)
        if scenario == "parse":
            assert [call.argv[-1] for call in calls] == ["run-one", "bad-command"]


@pytest.mark.parametrize("code,verdict,expected", [
    pytest.param(1, "FAIL", ([], True), id="fails-on-base"),
    pytest.param(0, "PASS", ([{"step": STEP, "check": None, "tests": []}], True), id="passes-on-base"),
])
def test_base_run(land_case, monkeypatch, code, verdict, expected):
    ports, team, folder = land_case
    record = folder / "record.json"
    ports.files.write_text(record, json.dumps({"result": verdict}))
    ports.proc.programs["/bin/sh"] = lambda invocation: (
        0, Result(0) if invocation.argv[1] == "-n" else
        Result(code, f"zone-test: {verdict} (exit {code}); record {record}\n".encode()))
    reset = Mock()
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", reset)
    entry = {"step": STEP, "check": None, "tests": []}
    rec = {"change_id": "A", "g7": [{"step": STEP, "command": "run-one"}], "g7_failures": [entry]}
    assert comparison.base_run(ports, team, rec, folder) == expected
    reset.assert_called_once_with(ports, team, rec, folder)


@pytest.mark.parametrize("scenario", [pytest.param("fault", id="trial-fault"),
                                      pytest.param("still-fails", id="trial-still-fails")])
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
    entries = [{"step": STEP, "check": None, "tests": []}]
    if scenario == "fault":
        ports.proc.programs["/bin/sh"] = lambda invocation: (0, Result(2))
        with pytest.raises(ToolFault):
            comparison._one_out(ports, team, rec, folder, "land-verdict", entries, [[members[0]]])
        reset.assert_called_once_with(ports, team, landed, folder)
    else:
        record = folder / "record.json"
        ports.files.write_text(record, json.dumps({"result": "FAIL"}))
        ports.proc.programs["/bin/sh"] = lambda invocation: (
            0, Result(0) if invocation.argv[1] == "-n" else
            Result(1, f"zone-test: FAIL (exit 1); record {record}\n".encode()))
        runs = comparison._one_out(ports, team, rec, folder, "land-verdict", entries,
                                   [[members[0]], [members[1]]])
        assert runs == [f"without A: {STEP} still fail", f"without B: {STEP} still fail"]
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
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, b"0123456789abcdef\n") if invocation.argv[1:] == (
        "rev-parse", f"refs/heads/{team.integration}") else Result(1))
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
        assert fault.reason == f"combined integration test step {STEP}: {failures[0]['fault']}"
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
        reason = f"combined integration test step {STEP}: {saved['g7_failures'][0]['fault']}"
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
        assert "combined integration test" in notes[0]
        if kind == "rerun":
            assert "combined integration tests rerun" in notes[0]
        rows = ports.files.read_text(team.dir / "validation-tool-faults.jsonl").splitlines()
        assert len(rows) == 1 and json.loads(rows[0])["commit"] == position
        shared = fault_log_path(ports.files.expanduser("~", strict=True))
        assert ports.files.exists(shared)
        lines = ports.files.read_text(shared).splitlines()
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None and fault.tool == "codeteam-land" and "combined integration test" in fault.reason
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


@pytest.mark.parametrize("scenario,has_g7", [
    ("single", True), ("single", False), ("batch", True), ("batch", False),
    ("off-path", True), ("off-path", False),
])
def test_land_verdict_removes_approval_result(land_case, scenario, has_g7):
    ports, team, folder = land_case
    team.zones = {"land": ["land"], "other": ["other"]}
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["land/file"] = b"base"
    git.stage(repo)
    base = git.commit(repo, "base")
    git.working(repo).files["land/file"] = b"changed"
    git.stage(repo)
    position = git.commit(repo, "landed")
    git.add_worktree(repo, str(folder), position, branch=team.integration)
    git.reset(repo, base)
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, git.resolve(repo, invocation.argv[-1]).encode()))
    ports.landing_members = landing_members
    ports.files.ensure_folder(team.repo / ".git")
    ports.files.write_text(team.dir / "ccwuji-setup.json", "{}")
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/integration": position}})
    ports.history.reset_integration = Mock(side_effect=lambda where, branch, origin: (git.reset(str(where), origin), origin)[1])
    member = {"change_id": "A", "zone": "land", "commit": position, "v55_set": "pair"}
    partner = {"change_id": "B", "zone": "other", "commit": base, "v55_set": "pair"}
    team.save_record(team.dir / "approvals" / f"{position}.json", {"commit_id": position, "zone": "land"})
    team.save_record(team.dir / "approvals" / f"{base}.json", {"commit_id": base, "zone": "other"})
    results = team.root / "results/land.jsonl"
    ports.files.ensure_folder(results.parent)
    seed = {"id": "approval-old", "name": "approval", "outcome": "pass", "revision": position, "scope": "land",
            "at": "1970-01-01T00:01:39Z", "actor": "kong", "evidence": ["land/approvals/old.json"]}
    ports.files.write_text(results, json.dumps(seed) + "\n")
    partner_results = team.root / "results/other.jsonl"
    partner_seed = {"id": "approval-partner", "name": "approval", "outcome": "pass", "revision": base,
                    "scope": "other", "at": "1970-01-01T00:01:39Z", "actor": "kong",
                    "evidence": ["land/approvals/partner.json"]}
    ports.files.write_text(partner_results, json.dumps(partner_seed) + "\n")
    if has_g7:
        ports.files.write_text(team.root / "results/integration.jsonl", json.dumps({
            "id": "g7-proof", "name": "g7-passed", "outcome": "fail", "revision": position,
            "scope": "integration", "at": "1970-01-01T00:01:39Z", "actor": "codeteam-land",
            "evidence": ["land/landed.log"]}) + "\n")
    entry = {"step": STEP, "check": None, "tests": []}
    rec = {"time": "2026-01-01T00:00:00", "base": base, "position": position,
           "g7": [{"step": STEP, "command": "run-one"}], "g7_failures": [entry]}
    rec.update({"batch": [member, partner]} if scenario == "batch" else member)
    team.save_record(team.dir / LANDING_FILE, rec)
    record = folder / "record.json"
    ports.files.write_text(record, json.dumps({"result": "PASS"}))
    ports.proc.programs["/bin/sh"] = lambda invocation: (
        0, Result(0) if invocation.argv[1] == "-n" else
        Result(0, f"zone-test: PASS (exit 0); record {record}\n".encode()))
    failure = "elsewhere/file:1 wrong" if scenario == "off-path" else "land/file:1 wrong"
    verdict.cmd_land_verdict(ports, team, SimpleNamespace(change=None, verdict="fail", failure=[failure]))
    rows = [json.loads(line) for line in ports.files.read_text(results).splitlines()]
    assert len(rows) == 2 and rows[0] == seed
    rows[-1].pop("id")
    assert rows[-1] == {"name": "approval", "outcome": "fail", "revision": position, "scope": "land",
                        "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land",
                        "evidence": ["g7-proof" if has_g7 else "land/landed.log"], "supersedes": "approval-old"}
    if scenario == "batch":
        assert ports.files.exists(team.dir / "approvals" / f"{base}.json")
        assert [json.loads(line) for line in ports.files.read_text(partner_results).splitlines()] == [partner_seed]
