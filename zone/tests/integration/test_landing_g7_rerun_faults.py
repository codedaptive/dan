# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.integration.serial_results import serial_results
from dan.landing.checks import comparison
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.land_files import LANDING_FILE, POSITIONS_FILE
from dan.landing.landing import verdict
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.testing.base_red_case import base_red_case  # noqa: F401
from dan.testing.landing_folders import landing_case  # noqa: F401


@pytest.mark.parametrize("exit_code,ids,log,missing,record_state", [
    pytest.param(0, ["command_line::parses_flags"],
                 "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 5 filtered out\n",
                 ["command_line::parses_flags"], "ok", id="pass-ran-none"),
    pytest.param(1, ["command_line::parses_flags"],
                 "test result: FAILED. 0 passed; 0 failed; 0 ignored; 0 measured; 5 filtered out\n",
                 ["command_line::parses_flags"], "ok", id="fail-ran-none"),
    pytest.param(0, ["command_line::parses_flags", "command_line::other"],
                 "test command_line::parses_flags ... ok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n",
                 ["command_line::other"], "ok", id="partial"),
    pytest.param(1, ["tests/app/test_red.py::test_base_red", "tests/app/test_red.py::test_gone"],
                 "FAILED tests/app/test_red.py::test_base_red\n0.01s call     tests/app/test_red.py::test_base_red\n"
                 "0.01s call     tests/app/test_red.py::test_other\n1 failed, 1 passed in 0.10s\n",
                 ["tests/app/test_red.py::test_gone"], "ok", id="by-file-partial"),
    pytest.param(0, ["command_line::parses_flags", "command_line::other"],
                 "test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n",
                 ["command_line::parses_flags", "command_line::other"], "ok", id="stray-count"),
    pytest.param(0, ["tests/app/test_red.py::test_base_red"], "0 passed in 0.10s\n",
                 ["tests/app/test_red.py::test_base_red"], "ok", id="by-file-pass-ran-none"),
    pytest.param(1, ["tests/app/test_red.py::test_base_red"], "0 failed in 0.10s\n",
                 ["tests/app/test_red.py::test_base_red"], "ok", id="by-file-fail-ran-none"),
    pytest.param(0, ["command_line::parses_flags"], "", ["command_line::parses_flags"],
                 "missing-record", id="missing-record"),
    pytest.param(0, ["command_line::parses_flags"], "", ["command_line::parses_flags"],
                 "missing-log", id="missing-log"),
    pytest.param(0, ["app-cli:command_line::parses_flags"], "test command_line::parses_flags ... ok\n",
                 [], "ok", id="bare-id-cargo-request"),
    pytest.param(0, ["command_line::parses_flags"], "test app-cli:command_line::parses_flags ... ok\n",
                 [], "ok", id="bare-id-cargo-log"),
    pytest.param(0, ["command_line::parses_flags"], "test command_line::parses_flags ... ignored\n",
                 [], "ok", id="cargo-ignored"),
    pytest.param(0, ["tests/app/test_red.py::test_base_red"],
                 "0.01s call     tests/app/test_red.py::test_base_red\n" + "output\n" * 40,
                 [], "ok", id="by-file-full-log"),
])
def test_base_run_requested_not_run(base_red_case, exit_code, ids, log, missing, record_state):
    ports, team, rec, folder = base_red_case
    team.m["land"]["jin"] = 0
    step = "tests app (tests/app)"
    by_file = ids[0].startswith("tests/")
    rec["g7"] = [{"step": step, "command": "make zone-test-one DIR=tests/app"}]
    rec["g7_failures"] = [{"step": step, "check": None, "tests": ids} | ({} if by_file else {"crate": "app_cli"})]
    before = json.loads(json.dumps(rec["g7_failures"]))

    def run(invocation):
        if invocation.argv[1] == "-n":
            return 0, Result(0, b"")
        record = Path(invocation.cwd) / ".test-record-base.json"
        if record_state == "ok":
            ports.files.write(record.parent / "base.log", log)
        if record_state != "missing-record":
            ports.files.write(record, json.dumps({"key": "base", "log": "base.log", "result": "FAIL" if exit_code else "PASS"}))
        output = f"zone-test: {'FAIL' if exit_code else 'PASS'} (exit {exit_code})"
        return 0, Result(exit_code, (output + (f"; record {record}" if record_state != "missing-record" else "") + "\n").encode())

    ports.proc.programs["/bin/sh"] = run
    ports.serial_results = serial_results
    if not missing:
        passing, backed = comparison.base_run(ports, team, rec, folder)
        assert backed is True and passing == before
    else:
        with pytest.raises(ToolFault, match="did not run") as fault:
            comparison.base_run(ports, team, rec, folder)
        assert step in str(fault.value)
        assert all(test in str(fault.value) for test in missing)
        assert all(test not in str(fault.value) for test in ids if test not in missing)
    assert rec["g7_failures"] == before


@pytest.mark.parametrize("case,reason,repeats", [
    pytest.param("launch-failure", "could not start", 1, id="launch-failure"),
    pytest.param("parse-failure", "does not parse", 1, id="parse-failure"),
    pytest.param("ran-none", "did not run", 1, id="ran-none"),
    pytest.param("ran-none", "did not run", 2, id="repeat-fault"),
])
def test_verdict_rerun_fault(base_red_case, case, reason, repeats):
    ports, team, member, folder = base_red_case
    ports.history.reset_integration = Mock(side_effect=lambda _folder, _branch, origin: origin)
    team.m["land"]["jin"] = 0
    team.zones["web"] = ["tests/web"]
    team.save_record(team.dir / "approvals/web-squash.json", {"commit_id": "web-squash", "zone": "web"})
    step = "tests app (tests/app)"
    rec = {"batch": [{key: member[key] for key in ("change_id", "zone", "commit", "position")},
                     {"change_id": "B", "zone": "web", "commit": "web-squash", "position": member["position"]}],
           "base": member["base"], "position": member["position"], "changed": [],
           "g7": [{"step": step, "command": "make zone-test-one DIR=tests/app"}],
           "g7_failures": [{"step": step, "check": None, "crate": "app_cli", "tests": ["command_line::parses_flags"]}]}
    if case == "parse-failure":
        step = "tests web (tests/web)"
        rec["g7"].append({"step": step, "command": "make zone-test-one DIR=tests/web"})
        rec["g7_failures"].append({"step": step, "check": None, "crate": "web", "tests": ["web::fails"]})
    team.save_record(team.dir / LANDING_FILE, rec)
    calls = []

    def run(invocation):
        calls.append(invocation.argv[1])
        if invocation.argv[1] == "-n":
            return 0, Result(2 if case == "parse-failure" and "DIR=tests/web" in invocation.argv[-1] else 0, b"")
        if case == "launch-failure":
            raise ProcessError("launch failed")
        record = Path(invocation.cwd) / ".test-record-base.json"
        ports.files.write(record.parent / "base.log", "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 5 filtered out\n")
        ports.files.write(record, json.dumps({"key": "base", "log": "base.log", "result": "PASS"}))
        return 0, Result(0, f"zone-test: PASS (exit 0); record {record}\n".encode())

    ports.proc.programs["/bin/sh"] = run
    ports.serial_results = serial_results
    for _ in range(repeats):
        with pytest.raises(SystemExit) as stopped:
            verdict.cmd_land_verdict(ports, team, SimpleNamespace(change=None, verdict="fail", failure=["command line flags failed"]))
        assert stopped.value.code == 5
        assert ports.files.exists(team.dir / LANDING_FILE)
        ports.history.reset_integration.assert_called_with(folder, team.integration, rec["position"])
        positions = json.loads(ports.files.read_text(team.dir / POSITIONS_FILE))
        assert positions["refs"][f"refs/heads/{team.integration}"] == rec["position"]
        assert positions["by"] == "land-verdict"
    assert all(ports.files.exists(team.dir / "approvals" / name) for name in ("squash.json", "web-squash.json"))
    assert not [(to, text) for to, kind, text in team.notifications if kind == "REQUEST" and to.startswith("Coord-")]
    notes = [text for to, kind, text in team.notifications if to == "creator" and kind == "NOTE"]
    assert len(notes) == 1 and reason in notes[0] and step in notes[0]
    if case == "ran-none":
        assert "command_line::parses_flags" in notes[0]
    assert f"tool fault at {rec['position'][:10]}: G7 rerun cannot run:" in notes[0]
    rows = [json.loads(line) for line in ports.files.read_text(team.dir / "validation-tool-faults.jsonl").splitlines()]
    assert len(rows) == 1 and rows[0]["commit"] == rec["position"]
    assert reason in rows[0]["reason"] and step in rows[0]["reason"]
    assert not comparison.landing_holds.squash_holds(ports, team)
    ports.history.publish.assert_not_called()
    if case == "parse-failure":
        assert calls == ["-n", "-n"]


@pytest.mark.parametrize("fault", [pytest.param("trial-parse", id="trial-parse")])
def test_off_path_trial_fault(base_red_case, fault):
    ports, team, member, folder = base_red_case
    team.m["land"]["jin"] = 0
    team.zones["web"] = ["tests/web"]
    team.save_record(team.dir / "approvals/web-squash.json", {"commit_id": "web-squash", "zone": "web"})
    step = "tests app (tests/app)"
    rec = {"batch": [{key: member[key] for key in ("change_id", "zone", "commit", "position")},
                     {"change_id": "B", "zone": "web", "commit": "web-squash", "position": member["position"]}],
           "base": member["base"], "position": member["position"], "changed": [],
           "g7": [{"step": step, "command": "make zone-test-one DIR=tests/app"}],
           "g7_failures": [{"step": step, "check": None, "crate": "app_cli", "tests": ["command_line::parses_flags"]}]}
    team.save_record(team.dir / LANDING_FILE, rec)
    ports.history.wuji.trees["web-squash"] = {}
    ports.history.squash_out = Mock(return_value="B")
    ports.history.resolve_revision = Mock(return_value=("B", "web-squash"))
    ports.history.land = Mock(return_value=SimpleNamespace(landed=True, position=member["position"], resolved=()))
    ports.proc.programs["git"] = lambda invocation: (
        0, Result(0, member["position"].encode() if invocation.argv[1] == "rev-parse" else b""))
    ran, trial = [], []

    def run(invocation):
        if invocation.argv[1] == "-n":
            if ran and fault == "trial-parse":
                trial.append(json.loads(ports.files.read_text(team.dir / LANDING_FILE)))
                return 0, Result(2, b"")
            return 0, Result(0, b"")
        ran.append(invocation.argv[-1])
        record = Path(invocation.cwd) / ".test-record-base.json"
        ports.files.write(record.parent / "base.log", "test command_line::parses_flags ... ok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")
        ports.files.write(record, json.dumps({"key": "base", "log": "base.log", "result": "PASS"}))
        return 0, Result(0, f"zone-test: PASS (exit 0); record {record}\n".encode())

    ports.proc.programs["/bin/sh"] = run
    ports.serial_results = serial_results
    with pytest.raises(ToolFault, match="does not parse") as stopped:
        comparison.off_path_failure(ports, team, rec, folder, "land-verdict", [], [])
    assert step in str(stopped.value)
    assert len(ran) == 1 and len(trial) == 1
    assert trial[0]["change_id"] == "B" and trial[0]["base"] == rec["base"]
    assert ports.history.reset_integration.call_count == 2
    ports.history.reset_integration.assert_called_with(folder, team.integration, trial[0]["base"])
    assert not [(to, text) for to, kind, text in team.notifications if kind == "REQUEST" and to.startswith("Coord-")]
    assert not comparison.landing_holds.squash_holds(ports, team)
    assert all(ports.files.exists(team.dir / "approvals" / name) for name in ("squash.json", "web-squash.json"))
