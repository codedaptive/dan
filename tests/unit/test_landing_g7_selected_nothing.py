import json
from functools import partial
from types import SimpleNamespace

import pytest

from dan.integration.loose_owned import loose_owned_tests
from dan.integration.rit_roots import rit_roots
from dan.integration.serial_results import serial_results
from dan.integration.zone_steps import zone_steps
from dan.landing.checks import g7, plan
from dan.landing.checks.failures import rerun_g7_steps
from dan.landing.checks.selection import zone_integration_tests
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.landing.landing import waiting
from dan.model.process import Result
from dan.program.zone_rules import ZoneRules
from dan.zone.plan_legs import plan_legs
from dan.zone.scope_dirs import scope_dirs
from landing_cases import case


@pytest.mark.parametrize("output,content,kind,expected,selected_nothing", [
    pytest.param("line", "def test_app(): pass\n", "tests", 3, True, id="line-with-zit"),
    pytest.param("summary", "def test_app(): pass\n", "tests", 3, True, id="summary-with-zit"),
    pytest.param("missing", "def test_app(): pass\n", "tests", 3, True, id="summary-missing-record"),
    pytest.param("missing-failed", "def test_app(): pass\n", "tests", 3, False, id="summary-missing-record-failed"),
    pytest.param("line", None, "tests", 0, False, id="line-without-zit"),
    pytest.param("summary", None, "tests", 0, False, id="summary-without-zit"),
    pytest.param("pass", "def test_app(): pass\n", "tests", 0, False, id="pass-summary"),
    pytest.param("line", "def rit_case(): pass\n", "rits", 3, True, id="rit-word-start"),
    pytest.param("line", "def test_app(): pass\ninherit_x = 1\n", "rits", 0, False, id="rit-not-word-start"),
])
def test_cmd_g7_run(case, capsys, output, content, kind, expected, selected_nothing):
    ports, team = case
    team.m["land"].update({"jin": 0, "rit_selector": "rit_", "test_globs": ["**/test_*.py"]})
    team.zones = {"app": ["app"]}
    team.m["lanes"] = [{"name": "app", "path": "app"}]
    folder = team.root / INTEGRATION_FOLDER
    path = "app/tests/integration/nested/test_app.py"
    ports.files.ensure_folder((folder / path).parent)
    if content is not None:
        ports.files.write_text(folder / path, content)
    ports.tree_files = lambda team, folder: [path] if content is not None else []
    ports.zone_integration_tests = partial(zone_integration_tests, ports)
    ports.rit_roots = partial(rit_roots, files=ports.files)
    record = folder / "record.json"
    if output not in ("missing", "missing-failed"):
        ports.files.write_text(record, json.dumps({"result": "NO TESTS" if output == "summary" else "PASS"}))
    code, text = {"line": (0, "test-one: app: no tests\n"),
                  "summary": (0, f"zone-test: NO TESTS (exit 0); record {record}\n"),
                  "missing": (0, f"zone-test: NO TESTS (exit 0); record {record}\n"),
                  "missing-failed": (1, f"zone-test: NO TESTS (exit 1); record {record}\n"),
                  "pass": (0, f"zone-test: PASS (exit 0); record {record}\n")}[output]
    ports.proc.programs["/bin/sh"] = lambda invocation: (0, Result(code, text.encode()))
    step = f"{kind} app (app)"
    landing = team.dir / LANDING_FILE
    team.save_record(landing, {"time": "t", "base": "origin",
                               "g7": [{"step": step, "command": "run-one"}]})
    with pytest.raises(SystemExit) as stopped:
        g7.cmd_g7_run(ports, team, None)
    assert stopped.value.code == expected
    saved = json.loads(ports.files.read_text(landing))
    assert [entry["step"] for entry in saved["g7_failures"]] == ([step] if expected == 3 else [])
    if expected == 3:
        assert (saved["g7_failures"][0].get("selected_nothing") is True) is selected_nothing
        assert (path in capsys.readouterr().out) is selected_nothing


def test_wait_for_verdict_jin_skips_step_planning(case):
    ports, team = case
    owns = ["app/src.py", "app/tests/integration/test_*.py"]
    team.m["land"].update({"jin": 2, "check": "", "test_globs": ["**/test_*.py"]})
    team.m["lanes"] = [{"name": "app", "owns": owns}]
    team.zones = {"app": owns}
    folder = team.repo
    test_file = "app/tests/integration/test_app.py"
    ports.files.ensure_folder((folder / test_file).parent)
    ports.files.write_text(folder / test_file, "def test_app(): pass\n")
    ports.files.write_text(folder / "app/src.py", "value = 1\n")
    ports.tree_files = lambda team, folder: [test_file, "app/src.py"]
    ports.zone_integration_tests = partial(zone_integration_tests, ports)
    zone = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone),
                                              plan_legs=partial(plan_legs, ports=zone))
    ports.zone_steps = partial(zone_steps, find_tool=ports.find_tool)
    ports.rit_roots = partial(rit_roots, files=ports.files)
    ports.proc.programs["git"] = lambda invocation: (0, Result(0))
    rec = {"change_id": "A", "commit": "tip", "base": "base", "changed": ["app/src.py"]}
    waiting.wait_for_verdict(ports, team, "A", rec, folder, "land-change")
    assert "g7" not in json.loads(ports.files.read_text(team.dir / LANDING_FILE))


@pytest.mark.parametrize("step,recorded,output,has_tests,command_fragment,expected", [
    pytest.param("tests app (no step)", "sh -c 'exit 1'", "pass", True, "--no-print-directory", [],
                 id="recorded-no-step-base-selects-and-passes"),
    pytest.param("tests app (no step)", "sh -c 'exit 1'", "nothing", True, "--no-print-directory",
                 [{"step": "tests app (no step)", "check": None, "tests": [], "selected_nothing": True}],
                 id="recorded-no-step-base-selects-nothing"),
    pytest.param("tests app (app)", "old-run", "pass", True, "--no-print-directory", [],
                 id="no-tests-base-selects-and-passes"),
    pytest.param("tests app (app)", "old-run", "nothing", True, "--no-print-directory",
                 [{"step": "tests app (app)", "check": None, "tests": [], "selected_nothing": True}],
                 id="no-tests-base-selects-nothing"),
    pytest.param("tests app (app)", "old-run", "fail", True, "--no-print-directory",
                 [{"step": "tests app (app)", "check": None, "tests": [], "selected_nothing": True}],
                 id="base-selection-fails"),
    pytest.param("tests app (app)", "old-run", "nothing", False, "zone-tool job submit",
                 [{"step": "tests app (app)", "check": None, "tests": [], "selected_nothing": True}],
                 id="base-holds-no-test-file"),
])
def test_rerun_g7_steps(case, step, recorded, output, has_tests, command_fragment, expected):
    ports, team = case
    team.m["land"].update({"jin": 0, "check": "", "test_globs": ["**/test_*.py"]})
    team.m["env"]["CODETEAM_KINDS_BY_NAME"] = "1"
    team.zones = {"app": ["app"]}
    team.m["lanes"] = [{"name": "app", "path": "app"}]
    if not has_tests:
        team.m["lanes"][0]["test"] = "make zone-test-one DIR=app"
    folder = team.root / INTEGRATION_FOLDER
    path = "app/tests/integration/test_app.py"
    ports.files.ensure_folder(folder / "app")
    if has_tests:
        ports.files.ensure_folder((folder / path).parent)
        ports.files.write_text(folder / path, "def test_app(): pass\n")
    ports.files.write_text(folder / "app/src.py", "value = 1\n")
    ports.tree_files = lambda team, folder: ([path] if has_tests else []) + ["app/src.py"]
    ports.zone_integration_tests = partial(zone_integration_tests, ports)
    zone = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone),
                                              plan_legs=partial(plan_legs, ports=zone))
    ports.zone_steps = partial(zone_steps, find_tool=ports.find_tool)
    ports.rit_roots = partial(rit_roots, files=ports.files)
    ports.loose_owned_tests = partial(loose_owned_tests, ports=ports)
    ports.serial_results = serial_results
    record = folder / "record.json"
    ports.files.write_text(record, json.dumps({"result": "FAIL" if output == "fail" else "PASS"}))
    calls = []

    def run(invocation):
        if invocation.argv[1] == "-n":
            return 0, Result(0)
        calls.append(invocation.argv[-1])
        if invocation.argv[-1] == "sh -c 'exit 1'":
            return 0, Result(1)
        if invocation.argv[-1] == "old-run":
            return 0, Result(0, b"test-one: app: no tests\n")
        code, text = {
            "pass": (0, f"zone-test: PASS (exit 0); record {record}\n"),
            "fail": (1, f"zone-test: FAIL (exit 1); record {record}\n"),
            "nothing": (0, "test-one: app: no tests\n"),
        }[output]
        return 0, Result(code, text.encode())

    ports.proc.programs["/bin/sh"] = run
    entry = {"step": step, "check": None, "tests": [], "selected_nothing": True}
    rec = {"change_id": "A", "commit": "tip", "zone": "app", "base": "base",
           "changed": ["app/src.py"], "g7": [{"step": step, "command": recorded}]}
    result = rerun_g7_steps(ports, team, folder, rec, [entry])
    assert recorded not in calls
    assert len(calls) == 1
    assert "DIR=app" in calls[0]
    assert command_fragment in calls[0]
    assert result == expected


def test_g7_commands_loose_owned_root(case):
    ports, team = case
    owns = ["src", "zone/tests/hook_cases", "zone/tests/integration/test_*_hook.py"]
    team.m = {"land": {"enabled": True, "jin": 0, "check": ""}, "env": {"CODETEAM_KINDS_BY_NAME": "1"},
              "lanes": [{"name": "app", "path": ".", "owns": owns}]}
    team.zones = {"app": owns}
    zone = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone),
                                              plan_legs=partial(plan_legs, ports=zone))
    ports.zone_steps = partial(zone_steps, find_tool=ports.find_tool)
    ports.loose_owned_tests = lambda *args: True
    ports.rit_roots = lambda *args, **kwargs: []
    ports.tree_files = lambda team, folder: ["zone/tests/integration/test_sample_hook.py"]
    ports.zone_integration_tests = partial(zone_integration_tests, ports)
    for name, content in [("src/hook.py", "value = 1\n"), ("zone/tests/hook_cases/input.json", "{}\n"),
                          ("zone/tests/integration/test_sample_hook.py", "def test_hook(): pass\n")]:
        target = team.repo / name
        ports.files.ensure_folder(target.parent)
        ports.files.write_text(target, content)
    steps = plan.g7_commands(ports, team, team.repo, "base", ["src/hook.py"])
    assert [step["step"] for step in steps] == ["tests app (.)"]
    command = steps[0]["command"]
    assert "DIR=." in command and "CLASS=land" in command
    assert "CODETEAM_KINDS_BY_NAME=1" in command and "DIR=zone/tests/hook_cases" not in command
