# codechi:test rit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.team import RequestTeam
from dan.landing.checks.g7 import cmd_g7_run
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.model.process import Result
from dan.testing.g7_marker import g7_marker
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize(
    "scenario,step,exit_code",
    [
        pytest.param("rerun-passes-after-fail", "app", 0, id="rerun-passes-after-fail"),
        pytest.param("rerun-fails", "lib", 3, id="rerun-fails"),
        pytest.param("no-prior-result", "app", 0, id="no-prior-result"),
        pytest.param("unknown-step", "nope", 5, id="unknown-step"),
        pytest.param("no-landing", "app", None, id="no-landing"),
        pytest.param("jin-2", "app", 5, id="jin-2"),
    ],
)
def test_g7_run_step(capsys, scenario, step, exit_code):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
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
    if scenario == "rerun-fails":
        record.update(g7_result={"steps": [{"step": "app", "outcome": "PASS"},
                                           {"step": "lib", "outcome": "PASS"}], "passed": 2, "failed": 0},
                      g7_failed=[])
    if scenario != "no-landing":
        team.save_record(path, record)
    runs = []

    def shell(invocation):
        runs.append(invocation)
        if scenario == "rerun-fails" and invocation.argv[-1] == "run lib":
            return 0, Result(1)
        return 0, Result(0, b"zone-test: PASS (exit 0, 1.0s); record .test-record-0271a3d94d89.json\n")

    ports.proc.programs["/bin/sh"] = shell
    with pytest.raises(SystemExit) as stop:
        cmd_g7_run(ports, team, SimpleNamespace(step=step))
    output = capsys.readouterr()
    if scenario == "no-landing":
        assert stop.value.code != 0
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
    assert [(run.argv, run.cwd) for run in runs] == [
        (("/bin/sh", "-c", f"run {step}"), team.root / INTEGRATION_FOLDER)
    ]
    assert saved["g7_started"] and saved["g7_pid"] == ports.pid
    passed_app = {"step": "app", "outcome": "PASS", "records": [".test-record-0271a3d94d89.json"]}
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
    else:
        assert saved["g7_result"] == {"steps": [passed_app], "passed": 1, "failed": 0}
        assert "g7_failed" not in saved and "g7_failures" not in saved
