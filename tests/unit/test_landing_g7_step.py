# codechi:test rit
import json
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.team import RequestTeam
from dan.integration.keep_stage2_records import keep_stage2_records
from dan.landing.checks.g7 import cmd_g7_run
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.landing.verdict import cmd_land_verdict
from dan.model.process import Result
from dan.testing.g7_marker import g7_marker
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize(
    "scenario,step,exit_code",
    [
        pytest.param("rerun-passes-after-fail", "app", 0, id="rerun-passes-after-fail"),
        pytest.param("rerun-fails", "lib", 3, id="rerun-fails"),
        pytest.param("partial-fails", "lib", 3, id="partial-fails"),
        pytest.param("no-prior-result", "app", 0, id="no-prior-result"),
        pytest.param("unknown-step", "nope", 5, id="unknown-step"),
        pytest.param("no-landing", "app", 5, id="no-landing"),
        pytest.param("jin-2", "app", 5, id="jin-2"),
        pytest.param("refused-record", "app", 3, id="refused-record"),
        pytest.param("refused-locked-record", "app", 3, id="refused-locked-record"),
        pytest.param("refused-line", "app", 3, id="refused-line"),
        pytest.param("refused-no-prior", "app", 3, id="refused-no-prior"),
        pytest.param("refused-all-record", None, 3, id="refused-all-record"),
        pytest.param("refused-all-line", None, 3, id="refused-all-line"),
        pytest.param("stopped-timeout", "app", 3, id="stopped-timeout"),
        pytest.param("stopped-signal", "app", 3, id="stopped-signal"),
        pytest.param("stopped-shell-signal", "app", 3, id="stopped-shell-signal"),
        pytest.param("killed-after-tests", "app", 3, id="killed-after-tests"),
    ],
)
def test_g7_run_step(capsys, monkeypatch, scenario, step, exit_code):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    ports.keep_stage2_records = partial(keep_stage2_records, ports=ports)
    ports.home = "/home/test"
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2 if scenario == "jin-2" else 0, "check": ""},
              "env": {"TMPDIR": "/tmp", "GROUP": "old", "CODETEAM_TEST_GROUP": "old"}}
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    ports.jin.files["src"] = "ok"
    ports.pid = g7_marker(ports, "live")["g7_pid"]
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, b"tip\n"))
    path = team.dir / LANDING_FILE
    record = {"time": "t", "base": "origin", "position": "tip",
              "g7": [{"step": "app", "command": "run app"}, {"step": "lib", "command": "run lib"}]}
    if scenario == "rerun-passes-after-fail":
        record.update(g7_result={"steps": [{"step": "app", "outcome": "FAIL"},
                                           {"step": "lib", "outcome": "PASS"}], "passed": 1, "failed": 1},
                      g7_failed=["app"], g7_failures=[{"step": "app", "check": None, "tests": []}])
    if (scenario == "rerun-fails" or (scenario.startswith("refused") and scenario != "refused-no-prior")
            or scenario.startswith("stopped-") or scenario == "killed-after-tests"):
        record.update(g7_result={"steps": [{"step": "app", "outcome": "PASS"},
                                           {"step": "lib", "outcome": "PASS"}], "passed": 2, "failed": 0},
                      g7_failed=[])
    if scenario.endswith("record"):
        team.save_record(Path("/refused.json"), {"result": "REFUSED", "reason": "REFUSED: queue unavailable"})
    if scenario != "no-landing":
        team.save_record(path, record)
    runs = []
    events = []
    if scenario == "refused-locked-record":
        lock, unlock = ports.files.lock, ports.files.unlock
        landing_tokens = set()
        notify, append, copy, atomic = team.notify, ports.files.append, ports.files.copy_metadata_and_bytes, ports.files.write_atomic
        keep = ports.keep_stage2_records

        def observe_lock(target, *args, **kwargs):
            token = lock(target, *args, **kwargs)
            if Path(target) == team.dir / "lock" and token is not None:
                landing_tokens.add(token)
                events.append("enter")
            return token

        def observe_unlock(token):
            unlock(token)
            if token in landing_tokens:
                landing_tokens.remove(token)
                events.append("exit")

        def observe_notify(to, kind, text):
            events.append(kind)
            return notify(to, kind, text)

        def observe_append(target, *args, **kwargs):
            if Path(target) == team.dir / "validation-tool-faults.jsonl":
                events.append("fault-row")
            return append(target, *args, **kwargs)

        def observe_copy(source, target):
            if team.dir / "stage2-records" in Path(target).parents:
                events.append("copy")
            return copy(source, target)

        def observe_atomic(target, *args, **kwargs):
            if Path(target) == path:
                events.append("landing")
            return atomic(target, *args, **kwargs)

        def observe_keep(*args, **kwargs):
            events.append("keep")
            return keep(*args, **kwargs)

        monkeypatch.setattr(ports.files, "lock", observe_lock)
        monkeypatch.setattr(ports.files, "unlock", observe_unlock)
        monkeypatch.setattr(team, "notify", observe_notify)
        monkeypatch.setattr(ports.files, "append", observe_append)
        monkeypatch.setattr(ports.files, "copy_metadata_and_bytes", observe_copy)
        monkeypatch.setattr(ports.files, "write_atomic", observe_atomic)
        ports.keep_stage2_records = observe_keep

    def shell(invocation):
        runs.append(invocation)
        if scenario in ("rerun-fails", "partial-fails") and invocation.argv[-1] == "run lib":
            return 0, Result(1)
        stopped = {
            "stopped-timeout": Result(124, b"zone-test: HUNG: no output for 900 s; stopped the run and every process under it\n"),
            "stopped-signal": Result(-9, b""),
            "stopped-shell-signal": Result(137, b""),
            "killed-after-tests": Result(137, b"==== 1 failed, 30 passed in 1.23s ====\n"),
        }
        if scenario in stopped and invocation.argv[-1] == "run app":
            return 0, stopped[scenario]
        if scenario.startswith("refused") and invocation.argv[-1] == "run app" and not (
            scenario == "refused-no-prior" and len(runs) > 1
        ):
            if scenario.endswith("record"):
                return 0, Result(2, b"zone-test: REFUSED (exit 2); record /refused.json\n")
            return 0, Result(5, b"zone-test: REFUSED: queue unavailable\n")
        return 0, Result(0, b"zone-test: PASS (exit 0, 1.0s); record .test-record-0271a3d94d89.json\n")

    ports.proc.programs["/bin/sh"] = shell
    with pytest.raises(SystemExit) as stop:
        cmd_g7_run(ports, team, SimpleNamespace(step=step))
    output = capsys.readouterr()
    if scenario == "refused-locked-record":
        start = len(events) - 1 - events[::-1].index("enter")
        end = len(events) - 1 - events[::-1].index("exit")
        for event in ("NOTE", "fault-row", "keep", "copy"):
            assert event in events[start + 1:end], (event, events)
        assert "landing" in events[start + 1:end], events
    if scenario == "no-landing":
        assert stop.value.code == exit_code
        assert "g7-run: no landing waits for a verdict" in output.err
        assert not runs
        return
    saved = json.loads(ports.files.read_text(path))
    if scenario in ("unknown-step", "jin-2"):
        assert stop.value.code == exit_code
        if scenario == "unknown-step":
            assert all(token in output.err for token in ("nope", "app", "lib"))
        else:
            assert "--step" in output.err and "jin" in output.err.lower()
        assert saved == record
        assert not runs and not ports.jin.calls
        return
    assert stop.value.code == exit_code
    if scenario.startswith("stopped-") or scenario == "killed-after-tests":
        assert saved["g7_failed"] == ["app"]
        notes = [text for to, kind, text in team.notifications if to == "creator" and kind == "NOTE"]
        if scenario == "killed-after-tests":
            assert saved["g7_failures"] == [{"step": "app", "check": None, "tests": []}]
            assert "g7_refused" not in saved
            assert not notes
        else:
            tokens = {"stopped-timeout": ("exit 124",), "stopped-signal": ("exit -9", "SIGKILL"),
                      "stopped-shell-signal": ("exit 137", "SIGKILL")}[scenario]
            assert saved["g7_failures"] == []
            assert len(saved["g7_refused"]) == 1
            assert saved["g7_refused"][0]["step"] == "app"
            assert all(token in saved["g7_refused"][0]["reason"] for token in tokens)
            assert len(notes) == 1 and "tool fault at" in notes[0]
            assert all(token in notes[0] for token in tokens)
        return
    if scenario == "refused-no-prior":
        assert "g7_failed" not in saved and "g7_failures" not in saved
        assert saved.get("g7_refused") == [{"step": "app", "reason": "REFUSED: queue unavailable"}]
        team.save_record(path, {k: v for k, v in saved.items() if k not in ("g7_started", "g7_pid", "g7_birth")})
        with pytest.raises(SystemExit) as retry:
            cmd_g7_run(ports, team, SimpleNamespace(step="app"))
        assert retry.value.code == 0
        saved = json.loads(ports.files.read_text(path))
        assert "g7_refused" not in saved
        return
    if scenario.startswith("refused"):
        assert saved["g7_failed"] == ["app"]
        assert saved["g7_failures"] == []
        assert saved["g7_refused"] == [{"step": "app", "reason": "REFUSED: queue unavailable"}]
        assert [(row["step"], row["outcome"]) for row in saved["g7_result"]["steps"]] == [
            ("app", "REFUSED"), ("lib", "PASS")
        ]
        notes = [text for to, kind, text in team.notifications if to == "creator" and kind == "NOTE"]
        assert len(notes) == 1 and "tool fault at" in notes[0] and "REFUSED: queue unavailable" in notes[0]
        return
    assert [(run.argv, run.cwd) for run in runs] == [
        (("/bin/sh", "-c", f"run {step}"), team.root / INTEGRATION_FOLDER)
    ]
    assert saved["g7_started"] and saved["g7_pid"] == ports.pid
    passed_app = {"step": "app", "outcome": "PASS", "records_missing": [".test-record-0271a3d94d89.json"]}
    if scenario == "rerun-passes-after-fail":
        assert output.out.splitlines()[-1] == "g7-run: 1 of 1 steps passed"
        assert saved["g7_result"] == {"steps": [passed_app, {"step": "lib", "outcome": "PASS"}],
                                      "passed": 2, "failed": 0}
        assert saved["g7_failed"] == [] and saved["g7_failures"] == []
    elif scenario == "rerun-fails":
        assert saved["g7_result"] == {"steps": [{"step": "app", "outcome": "PASS"},
                                                 {"step": "lib", "outcome": "FAIL"}],
                                      "passed": 1, "failed": 1}
        assert saved["g7_failed"] == ["lib"]
        assert saved["g7_failures"] == [{"step": "lib", "check": None, "tests": []}]
    elif scenario == "partial-fails":
        assert saved["g7_result"] == {"steps": [{"step": "lib", "outcome": "FAIL"}], "passed": 0, "failed": 1}
        assert "g7_failed" not in saved
        assert saved["g7_failures"] == [{"step": "lib", "check": None, "tests": []}]
    else:
        assert saved["g7_result"] == {"steps": [passed_app], "passed": 1, "failed": 0}
        assert "g7_failed" not in saved and "g7_failures" not in saved


@pytest.mark.parametrize("verdict,failures", [pytest.param("pass", [], id="pass"),
                                               pytest.param("fail", ["app/test.py:1 failure"], id="fail")])
def test_land_verdict_g7_refused(landing_case, capsys, monkeypatch, verdict, failures):
    ports, team = landing_case
    monkeypatch.setattr("dan.landing.landing.require_intact.still_landed", lambda p, t, record: record)
    team.m = {"land": {"jin": 0}}
    path = team.dir / LANDING_FILE
    approval = team.dir / "approvals/squash.json"
    ports.files.ensure_folder(approval.parent)
    team.save_record(approval, {"commit_id": "squash", "zone": "app"})
    team.save_record(path, {"change_id": "A", "zone": "app", "commit": "squash", "position": "tip",
                            "g7_failed": ["app"], "g7_failures": [],
                            "g7_refused": [{"step": "app", "reason": "REFUSED: queue unavailable"}]})
    before = ports.files.read_text(path)
    with pytest.raises(SystemExit) as stop:
        cmd_land_verdict(ports, team, SimpleNamespace(change=None, verdict=verdict, failure=failures))
    assert stop.value.code == 5
    assert "app" in capsys.readouterr().err
    assert ports.files.read_text(path) == before
    assert ports.files.exists(approval)
    assert not any(kind == "REQUEST" for _, kind, _ in team.notifications)


@pytest.mark.parametrize("case", ["added", "check-again"])
def test_land_verdict_partial_failure(landing_case, monkeypatch, case):
    ports, team = landing_case
    monkeypatch.setattr("dan.landing.landing.require_intact.still_landed", lambda p, t, record: record)
    ports.history.publish = Mock()
    team.m = {"land": {"jin": 0}}
    path = team.dir / LANDING_FILE
    approval = team.dir / "approvals/squash.json"
    ports.files.ensure_folder(approval.parent)
    team.save_record(approval, {"commit_id": "squash", "zone": "app"})
    record = {"change_id": "A", "zone": "app", "commit": "squash", "position": "tip",
              "g7": [{"step": "app", "command": "run app"}, {"step": "lib", "command": "run lib"}],
              "g7_result": {"steps": [{"step": "lib", "outcome": "FAIL"}], "passed": 0, "failed": 1},
              "g7_failures": [{"step": "lib", "check": None, "tests": []}]}
    if case == "added":
        record.update(added="2026-12-27T10:00:00+00:00", g7_started="2026-12-27T11:00:00+00:00")
    else:
        record["g7_check_again"] = True
    team.save_record(path, record)
    before = ports.files.read_text(path)
    with pytest.raises(SystemExit) as stop:
        cmd_land_verdict(ports, team, SimpleNamespace(change=None, verdict="pass", failure=[]))
    assert stop.value.code == 5
    assert ports.files.read_text(path) == before
    assert ports.files.exists(approval)
    ports.history.publish.assert_not_called()
