# codechi:test zit

import json
import shlex
import subprocess
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.team import RequestTeam
from dan.integration.keep_stage2_records import keep_stage2_records
from dan.integration.loose_owned import loose_owned_tests
from dan.integration.rit_roots import rit_roots
from dan.integration.zone_steps import zone_steps
from dan.landing.checks import g7
from dan.landing.checks.plan import g7_test_commands
from dan.landing.folders.failed_ids import failed_ids
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.model.process import Result
from dan.program.zone_rules import ZoneRules
from dan.testing.g7_marker import g7_marker
from dan.testing.landing_folders import folder_case
from dan.zone.scope_dirs import scope_dirs


@pytest.fixture
def case():
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    ports.keep_stage2_records = partial(keep_stage2_records, ports=ports)
    team.lab = False
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp", "GROUP": "old", "CODETEAM_TEST_GROUP": "old"}}
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    ports.jin.files["src"] = "ok"
    return ports, team


@pytest.mark.parametrize("scenario", ["plans-and-runs", "runs-and-fails", "empty-plan", "changed-between",
                                      "no-tests-line", "no-tests-summary", "no-tests-line-zone-tests",
                                      "no-tests-summary-zone-tests", "no-tests-summary-unit-tests"])
def test_g7_run_plans_missing_steps(case, capsys, scenario):
    ports, team = case
    ports.pid = g7_marker(ports, "live")["g7_pid"]
    team.m["land"].update({"jin": 0, "check": "", "test_owners": "test-owners.json",
                           "test_globs": ["**/test_*.py"]})
    has_zone_tests = scenario.endswith("-zone-tests")
    tree = {"no-tests-summary-unit-tests": ["app/tests/unit/test_app.py"]}.get(
        scenario, ["app/tests/integration/test_app.py"] if has_zone_tests else [])
    team.zones = {"app": ["app"] if tree else []}
    ports.tree_files = lambda team, folder: tree
    team.files.write_text(team.repo / "test-owners.json", json.dumps({"lanes": {"app": []}}))
    ports.rit_roots = Mock()
    path = team.dir / LANDING_FILE
    changed = [] if scenario == "empty-plan" else ["README.md"]
    record = {
        "time": "t",
        "base": "origin",
        "position": "tip",
        "changed": changed,
        "batch": [{"changed": changed}],
    }
    team.save_record(path, record)
    planned = [{"step": "tests app (.)", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; run tests\n)"}]
    runs = []

    def shell(invocation):
        runs.append(invocation)
        if scenario == "runs-and-fails":
            return 0, Result(1)
        if scenario.startswith("no-tests-line"):
            return 0, Result(0, b"test-one: zone/tests/hook_cases: no tests\n")
        if scenario.startswith("no-tests-summary"):
            return 0, Result(0, b"zone-test: NO TESTS (exit 0); record .test-record-0271a3d94d89.json\n")
        return 0, Result(0, b"zone-test: PASS (exit 0, 1.0s); record .test-record-0271a3d94d89.json\n")

    ports.proc.programs["/bin/sh"] = shell
    if scenario in ("plans-and-runs", "runs-and-fails") or scenario.startswith("no-tests-"):
        ports.zone_steps = lambda *args, **kwargs: [("tests app (.)", "run tests")]
    elif scenario == "changed-between":
        def zone_steps(*args, **kwargs):
            changed_record = json.loads(ports.files.read_text(path))
            changed_record["time"] = "later"
            team.save_record(path, changed_record)
            return [("tests app (.)", "run tests")]

        ports.zone_steps = zone_steps

    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)

    row = json.loads(ports.files.read_text(path))
    if scenario == "plans-and-runs":
        assert stop.value.code == 0
        assert row.get("g7") == planned and row.get("g7_failed") == []
        assert runs[0].cwd == team.root / INTEGRATION_FOLDER
        assert runs[0].argv == ("/bin/sh", "-c", planned[0]["command"])
        assert capsys.readouterr().out.splitlines()[-1] == "g7-run: 1 of 1 steps passed"
        assert row["g7_result"] == {
            "steps": [{"step": "tests app (.)", "outcome": "PASS", "records_missing": [".test-record-0271a3d94d89.json"]}],
            "passed": 1, "failed": 0,
        }
    elif scenario == "runs-and-fails":
        assert stop.value.code == 3
        assert row.get("g7_failed") == ["tests app (.)"]
        assert row["g7_result"] == {
            "steps": [{"step": "tests app (.)", "outcome": "FAIL"}], "passed": 0, "failed": 1,
        }
    elif scenario.startswith("no-tests-"):
        output = capsys.readouterr().out
        if has_zone_tests:
            assert stop.value.code == 3
            assert row["g7_failed"] == ["tests app (.)"]
            assert row["g7_result"]["steps"][0]["step"] == "tests app (.)"
            assert row["g7_result"]["steps"][0]["outcome"] == "FAIL"
            assert row["g7_result"]["passed"] == 0
            assert "tests app (.): selected no tests (NO TESTS)" in output
            assert output.splitlines()[-1] == "g7-run: 0 of 1 steps passed"
        else:
            assert stop.value.code == 0
            assert row["g7_failed"] == []
            assert row["g7_result"]["steps"][0]["step"] == "tests app (.)"
            assert row["g7_result"]["steps"][0]["outcome"] == "PASS"
            assert row["g7_result"]["passed"] == 1
            assert output.splitlines()[-1] == "g7-run: 1 of 1 steps passed"
    elif scenario == "empty-plan":
        assert stop.value.code == 0
        assert row.get("g7") == [] and "g7_started" not in row
        assert capsys.readouterr().out.splitlines()[-1] == "g7-run: no G7 steps wait"
    else:
        assert stop.value.code == 3
        assert "g7-run: the waiting landing changed" in capsys.readouterr().err
        assert "g7" not in row and not runs


@pytest.mark.parametrize(
    "selector,content,exit_code,failed_count",
    [
        pytest.param(None, "def test_app(): pass\n", 3, 1, id="no-step-zit-file"),
        pytest.param(None, None, 0, 0, id="no-step-no-file"),
        pytest.param("rit_", "def test_app(): pass\n", 0, 0, id="rit-selector-only-zits"),
        pytest.param("rit_", "def rit_case(): pass\n", 3, 1, id="rit-selector-rit-file"),
    ],
)
def test_g7_run_reached_zone_without_step(case, capsys, tmp_path, selector, content, exit_code, failed_count):
    ports, team = case
    ports.pid = g7_marker(ports, "live")["g7_pid"]
    team.m["land"].update({"jin": 0, "check": "", "test_owners": "test-owners.json",
                           "test_globs": ["**/test_*.py"], "contracts": {"README.md": ["app"]}})
    if selector is not None:
        team.m["land"]["rit_selector"] = selector
    team.zones = {"app": ["app"]}
    team.files.write_text(team.repo / "test-owners.json", json.dumps({"lanes": {"app": []}}))
    test_file = "app/tests/integration/test_app.py"
    tree = [test_file] if content is not None else []
    if content is not None:
        path = team.root / INTEGRATION_FOLDER / test_file
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, content)
    ports.tree_files = lambda team, folder: tree
    ports.rit_roots = partial(rit_roots, files=ports.files)
    reached = []

    def no_steps(team, folder, zones, paths, **kwargs):
        reached.extend(zones)
        return []

    def shell(invocation):
        result = subprocess.run(invocation.argv, cwd=tmp_path, env=invocation.env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        return 0, Result(result.returncode, result.stdout)

    ports.zone_steps = no_steps
    ports.proc.programs["/bin/sh"] = shell
    path = team.dir / LANDING_FILE
    changed = ["README.md"]
    team.save_record(path, {"time": "t", "base": "origin", "position": "tip",
                            "changed": changed, "batch": [{"changed": changed}]})

    with pytest.raises(SystemExit) as stop:
        g7.cmd_g7_run(ports, team, None)

    output = capsys.readouterr().out
    failed = json.loads(ports.files.read_text(path)).get("g7_failed", [])
    assert "app" in reached
    assert stop.value.code == exit_code
    assert len(failed) == failed_count
    if failed_count:
        assert test_file in output
        assert "app" in failed[0]


def test_g7_test_commands_selects_root_for_loose_owned_tests(case):
    ports, team = case
    owns = ["src", "zone/tests/hook_cases", "zone/tests/integration/test_*_hook.py"]
    team.m = {"land": {"jin": 0}, "env": {"CODETEAM_KINDS_BY_NAME": "1"},
              "lanes": [{"name": "app", "path": ".", "owns": owns}]}
    team.zones = {"app": owns}
    zone = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone))
    ports.loose_owned_tests = partial(loose_owned_tests, ports=ports)
    ports.rit_roots = partial(rit_roots, files=ports.files)
    ports.zone_steps = partial(zone_steps, find_tool=ports.find_tool)
    for name, content in [("src/hook.py", "value = 1\n"),
                          ("zone/tests/hook_cases/input.json", "{}\n"),
                          ("zone/tests/integration/test_sample_hook.py", "def test_hook(): pass\n")]:
        target = team.repo / name
        ports.files.ensure_folder(target.parent)
        ports.files.write_text(target, content)

    steps = g7_test_commands(ports, team, team.repo, ["app"], ["src/hook.py"])

    assert [step["step"] for step in steps] == ["tests app (.)"]
    tokens = shlex.split(steps[0]["command"])
    assert "zone-test-one" in tokens
    assert "DIR=." in tokens
    assert "CLASS=land" in tokens
    assert "CODETEAM_KINDS_BY_NAME=1" in tokens
    assert f"CODETEAM_OWNS={':'.join(owns)}" in tokens
    assert all("DIR=zone/tests/hook_cases" not in step["command"] for step in steps)


@pytest.mark.parametrize("outcome,code,missing", [
    pytest.param("PASS", 0, False, id="passed-record"),
    pytest.param("FAIL", 1, False, id="failed-record"),
    pytest.param("PASS", 0, True, id="missing-record"),
])
def test_g7_run_keeps_evidence_per_candidate(case, outcome, code, missing):
    ports, team = case
    ports.pid = g7_marker(ports, "live")["g7_pid"]
    team.m["land"].update({"jin": 0, "check": "", "test_owners": "test-owners.json"})
    team.zones = {"app": []}
    team.files.write_text(team.repo / "test-owners.json", json.dumps({"lanes": {"app": []}}))
    ports.zone_steps = lambda *args, **kwargs: [("app", "run tests")]
    ports.rit_roots = Mock()
    folder = team.root / INTEGRATION_FOLDER
    ports.files.ensure_folder(folder)
    path = team.dir / LANDING_FILE

    def shell(invocation):
        if not missing:
            record = {"result": outcome, "time": time, "log": ".test-record-0271a3d94d89.log"}
            ports.files.write_text(folder / ".test-record-0271a3d94d89.json", json.dumps(record))
            ports.files.write_text(folder / ".test-record-0271a3d94d89.log", content)
        return 0, Result(code, f"zone-test: {outcome} (exit {code}); record .test-record-0271a3d94d89.json\n".encode())

    ports.proc.programs["/bin/sh"] = shell
    results = []
    for position, time, content in [("1111111111aaaa", "first", "FAILED tests/test_app.py::test_first\n"),
                                    ("2222222222bbbb", "second", "FAILED tests/test_app.py::test_second\n")]:
        team.save_record(path, {"time": time, "position": position, "base": "origin",
                                "changed": ["README.md"], "batch": [{"changed": ["README.md"]}]})
        with pytest.raises(SystemExit) as stop:
            g7.cmd_g7_run(ports, team, None)
        assert stop.value.code == (3 if code else 0)
        results.append(json.loads(ports.files.read_text(path))["g7_result"]["steps"][0])

    if missing:
        assert results == [{"step": "app", "outcome": "PASS", "records_missing": [".test-record-0271a3d94d89.json"]}] * 2
    else:
        for result, key, time, test in zip(results, ("g7-1111111111", "g7-2222222222"), ("first", "second"),
                                           ("test_first", "test_second")):
            assert result["step"] == "app" and result["outcome"] == outcome
            assert len(result["records"]) == 1
            assert Path(result["records"][0]).parent == team.dir / "stage2-records" / key
            kept = json.loads(ports.files.read_text(result["records"][0]))
            assert (kept["result"], kept["time"]) == (outcome, time)
            assert failed_ids(ports, folder, [result]) == ([f"tests/test_app.py::{test}"] if code else [])
