# codechi:test zit
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.integration.serial_results import serial_results
from dan.landing.checks import comparison
from dan.landing.checks.plan import INTEGRATION_COMMAND
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing import verdict
from dan.landing.landing.membership import landing_members
from dan.landing.review.findings import all_findings
from dan.model.process import Result
from dan.testing.base_red_case import base_red_case  # noqa: F401
from dan.testing.landing_folders import landing_case  # noqa: F401


@pytest.mark.parametrize("case,rerun_result,expected_count", [
    pytest.param("base-red", "FAIL", 0, id="base-red"),
    pytest.param("passes-on-base", "PASS", 1, id="passes-on-base"),
    pytest.param("unmappable", "FAIL", 1, id="unmappable"),
    pytest.param("lane-test", "FAIL", 0, id="lane-test"),
    pytest.param("unnamed-fail", "FAIL", 1, id="unnamed-fail"),
    pytest.param("rust-crate", "FAIL", 0, id="rust-crate"),
    pytest.param("rust-grouped-make", "FAIL", 0, id="grouped-make"),
    pytest.param("rust-unplaced", "FAIL", 1, id="rust-unplaced"),
    pytest.param("rust-different-failure", "FAIL", 1, id="rust-different-failure"),
    pytest.param("hung-both", "HUNG", 0, id="hung-both"),
    pytest.param("hung-vs-fail", "FAIL", 1, id="hung-vs-fail"),
    pytest.param("empty-vs-fail", "FAIL", 1, id="empty-vs-fail"),
])
def test_base_run(base_red_case, tmp_path, case, rerun_result, expected_count):
    ports, team, rec, folder = base_red_case
    team.m["land"]["jin"] = 0
    rust = case.startswith("rust-")
    hung = case.startswith("hung-")
    if case == "lane-test":
        team.m["lanes"] = [{"name": "app", "test": "make lane-app-tests"}]
    step = "tests app (tests/app)"
    command = "make lane-app-tests" if case == "lane-test" else "make --no-print-directory zone-test-one DIR=tests/app CLASS=land"
    if case == "rust-grouped-make":
        command = INTEGRATION_COMMAND.format("/usr/bin/lockf -k .cargo-gate.lock " + command)
    test = ("command_line::parses_flags" if rust else "tests/app/gone.py::test_x" if case == "unmappable"
            else "tests/app/test_red.py::test_base_red")
    rec["g7"] = [{"step": step, "command": command}]
    rec["g7_failures"] = [{"step": step, "check": None, "tests": []}]
    rec["g7_result"] = {"steps": [{"step": step, "outcome": "HUNG" if hung else "FAIL",
                                   "records": [".test-record-g7.json"]}], "passed": 0, "failed": 1}
    ports.files.ensure_folder(folder / "tests/app")
    ports.files.write(folder / "tests/app/test_red.py", "def test_base_red(): pass\n")
    if rust and case != "rust-unplaced":
        ports.files.write(folder / "tests/app/Cargo.toml", '[package]\nname = "app-cli"\nversion = "0.1.0"\n')
    g7_log = f"test {test} ... FAILED\n" if rust else f"FAILED {test}\n"
    ports.files.write(folder / "g7.log", "" if hung or case == "empty-vs-fail" else g7_log)
    ports.files.write(folder / ".test-record-g7.json", json.dumps(
        {"key": "g7", "log": "g7.log", "counts": [], "result": "HUNG" if hung else "FAIL"}))
    commands = []

    def run(invocation):
        if invocation.argv[1] == "-n":
            return 0, Result(0, b"")
        commands.append(invocation.argv[-1])
        root = Path(invocation.cwd)
        base_test = "command_line::other" if case == "rust-different-failure" else test
        log = f"test {base_test} ... FAILED\n" if rust else f"FAILED {base_test}\n"
        if rust:
            ran = f"test {test} ... ok\n" if case == "rust-different-failure" else ""
            count = "test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out\n"
        else:
            ran = f"0.01s call     {test}\n"
            count = "1 failed in 0.10s\n" if rerun_result == "FAIL" else "1 passed in 0.10s\n"
        ports.files.write(root / "base.log", (log if rerun_result == "FAIL" and case != "unnamed-fail" else "") + ran + count)
        record = root / ".test-record-base.json"
        ports.files.write(record, json.dumps(
            {"key": "base", "log": "base.log", "counts": [], "result": rerun_result}))
        ports.files.set_times(record, (2000000000, 2000000000))
        code = 124 if rerun_result == "HUNG" else int(rerun_result == "FAIL")
        return 0, Result(code, f"zone-test: {rerun_result} (exit {code}); record {record}\n".encode())

    ports.proc.programs["/bin/sh"] = run
    ports.serial_results = serial_results
    passing, backed = comparison.base_run(ports, team, rec, folder)
    assert backed is True
    assert len(passing) == expected_count
    if expected_count:
        assert passing[0]["step"] == step
    if case in ("unmappable", "rust-unplaced"):
        assert passing[0]["unplaced"] == [test]
        assert test in comparison._named(passing)
        assert commands == []
    elif rust:
        if case == "rust-grouped-make":
            assert subprocess.run(["/bin/sh", "-n", "-c", commands[0]], capture_output=True).returncode == 0
            script = tmp_path / "make"
            script.write_text('#!/bin/sh\nprintf "CARGO_TEST_ARGS=%s\\n" "$CARGO_TEST_ARGS"\n')
            script.chmod(0o755)
            result = subprocess.run(["/bin/sh", "-c", commands[0]], cwd=tmp_path,
                                    env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
                                    capture_output=True, text=True)
            assert result.returncode == 0
            assert result.stdout.strip() == "CARGO_TEST_ARGS=-- --exact command_line::parses_flags"
        assert commands == ["( export CARGO_TEST_ARGS='-- --exact command_line::parses_flags'; " + command + "\n)"]
    elif case == "empty-vs-fail":
        assert commands == []
        assert step in comparison._named(passing)
    elif case in ("lane-test", "hung-both", "hung-vs-fail"):
        assert commands == [command]
        if case == "hung-both":
            assert "unplaced" not in rec["g7_failures"][0]
    else:
        assert commands and all("DIR=tests/app/test_red.py" in cmd for cmd in commands)
        assert all(cmd != command and "DIR=tests/app " not in cmd for cmd in commands)


def test_saved_g7_failure_verdict(base_red_case):
    ports, team, rec, folder = base_red_case
    team.m["land"]["jin"] = 0
    step = "tests app (tests/app)"
    command = "make --no-print-directory zone-test-one DIR=tests/app CLASS=land"
    other = "tests app (tests/other)"
    test = "command_line::parses_flags"
    rec["g7"] = [{"step": step, "command": command},
                 {"step": other, "command": "make zone-test-one DIR=tests/other"}]
    rec["g7_result"] = {"steps": [{"step": step, "outcome": "FAIL", "records": ["kept/g7.json"]},
                                  {"step": other, "outcome": "PASS", "records": []}], "passed": 1, "failed": 1}
    rec["g7_failures"] = [{"step": step, "check": None, "tests": []}]
    team.save_record(team.dir / LANDING_FILE, rec)
    ports.files.ensure_folder(folder / "tests/app")
    ports.files.write(folder / "tests/app/Cargo.toml", '[package]\nname = "app-cli"\nversion = "0.1.0"\n')
    ports.files.ensure_folder(folder / "kept")
    ports.files.write(folder / "kept/g7.log", f"test {test} ... FAILED\n")
    ports.files.write(folder / "kept/g7.json", json.dumps({"key": "g7", "log": "g7.log", "result": "FAIL"}))
    ports.landing_members = landing_members
    ports.history.wuji.trees[rec["commit"]] = {}
    ports.history.squash_out = Mock(return_value="A")
    ports.history.resolve_revision = Mock(return_value=("A", "squash"))
    ports.history.land = Mock(return_value=SimpleNamespace(landed=True, position=rec["position"], resolved=()))
    ports.proc.programs["git"] = lambda invocation: (
        0, Result(0, rec["position"].encode() if invocation.argv[1] == "rev-parse" else b""))
    commands = []

    def run(invocation):
        if invocation.argv[1] == "-n":
            return 0, Result(0, b"")
        commands.append(invocation.argv[-1])
        assert commands == ["( export CARGO_TEST_ARGS='-- --exact command_line::parses_flags'; " + command + "\n)"]
        root = Path(invocation.cwd)
        record = root / ".test-record-base.json"
        ports.files.write(root / "base.log", f"test {test} ... FAILED\ntest result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out\n")
        ports.files.write(record, json.dumps({"key": "base", "log": "base.log", "counts": [], "result": "FAIL"}))
        ports.files.set_times(record, (2000000000, 2000000000))
        return 0, Result(1, f"zone-test: FAIL (exit 1); record {record}\n".encode())

    ports.proc.programs["/bin/sh"] = run
    ports.serial_results = serial_results
    with pytest.raises(RuntimeError, match="publish reached"):
        verdict.cmd_land_verdict(ports, team, SimpleNamespace(
            change=None, verdict="fail", failure=["command line flags failed"]))
    assert commands == ["( export CARGO_TEST_ARGS='-- --exact command_line::parses_flags'; " + command + "\n)"]
    assert "g7-no-new-failure" in ports.history.wuji.evidence[rec["position"]]


@pytest.mark.parametrize("outcome", ["fails-on-base", "one-out-sends-back", "none-clears"])
def test_g7_fail_verdict_unowned_batch(base_red_case, monkeypatch, outcome):
    ports, team, member, folder = base_red_case
    team.zones["web"] = ["tests/web"]
    team.save_record(team.dir / "approvals/web-squash.json", {"commit_id": "web-squash", "zone": "web"})
    rec = {"batch": [{key: member[key] for key in ("change_id", "zone", "commit", "position")},
                     {"change_id": "B", "zone": "web", "commit": "web-squash", "position": member["position"]}],
           "base": member["base"], "position": member["position"],
           "result_ids": member["result_ids"], "changed": [], "g7_jin_failed": ["test_something_red"]}
    team.save_record(team.dir / LANDING_FILE, rec)
    monkeypatch.setattr(ports.jin, "tests_for", Mock(return_value=[]))
    landings = []
    held = []
    wait = Mock()

    def land_batch(ports, team, ids, *, zones):
        landings.append(ids)
        return folder, {**rec, "batch": [m for m in rec["batch"] if m["change_id"] in ids]}

    monkeypatch.setattr(comparison.landing_assemble, "land_batch", land_batch)
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", Mock(return_value=rec["base"]))
    monkeypatch.setattr(comparison.landing_holds, "hold_squash", lambda p, t, change, why: held.append(change))
    monkeypatch.setattr(comparison.landing_waiting, "wait_for_verdict", wait)
    outcomes = iter(["fail"] if outcome == "fails-on-base" else
                    ["pass", "fail", "pass" if outcome == "one-out-sends-back" else "fail"])

    def prove(root, *, level, base=None, within=None, env=None):
        result = next(outcomes)
        return {"exit": int(result == "fail"), "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
                "tests": [{"test": "test_something_red", "outcome": result, "message": "",
                           "disputed": False, "answered": False, "result_id": "result"}],
                "refusal": None, "findings": [], "feedback": []}

    monkeypatch.setattr(ports.jin, "prove", Mock(side_effect=prove))
    try:
        verdict.cmd_land_verdict(ports, team, SimpleNamespace(
            change=None, verdict="fail", failure=["test_something_red"]))
    except RuntimeError as exc:
        assert outcome == "fails-on-base" and str(exc) == "publish reached"

    assert landings == ([["A", "B"]] if outcome == "fails-on-base" else [["B"], ["A"]])
    assert ports.jin.prove.call_count == (1 if outcome == "fails-on-base" else 3)
    assert wait.call_count == int(outcome == "one-out-sends-back")
    assert ports.jin.prove.called
    assert ports.jin.prove.call_args_list[0].kwargs["level"] == "rit"
    requests = [(to, text) for to, kind, text in team.notifications if kind == "REQUEST"]
    member_requests = [(to, text) for to, text in requests
                       if to in ("Coord-app", "Coord-web") and not text.startswith("FIX-FORWARD ")]
    assert ports.files.exists(team.dir / "approvals/squash.json")
    if outcome == "fails-on-base":
        assert member_requests == []
        assert ports.files.exists(team.dir / "approvals/web-squash.json")
        ports.history.publish.assert_called_once()
        assert "g7-no-new-failure" in ports.history.wuji.evidence[rec["position"]]
        rows = [row for row in all_findings(team, ports=ports) if row["by"] == "G7"]
        assert len(rows) == 1 and rows[0]["zone"] == "orc" and rows[0]["what"] == "test_something_red"
    elif outcome == "one-out-sends-back":
        assert len(member_requests) == 1 and member_requests[0][0] == "Coord-web"
        assert not ports.files.exists(team.dir / "approvals/web-squash.json")
        ports.history.publish.assert_not_called()
    else:
        assert member_requests == []
        ports.history.publish.assert_not_called()
        orc = [text for to, text in requests if to == team.c("orchestrator", "orc")
               and "G7 batch A, B" in text]
        assert len(orc) == 1
        assert held == ["A", "B"]
