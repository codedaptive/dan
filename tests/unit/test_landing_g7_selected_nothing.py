import json
from functools import partial
from types import SimpleNamespace

import pytest

from dan.integration.rit_roots import rit_roots
from dan.integration.serial_results import serial_results
from dan.integration.zone_steps import zone_steps
from dan.landing.checks import g7, plan
from dan.landing.checks.failures import rerun_g7_steps
from dan.landing.checks.selection import zone_integration_tests
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE
from dan.model.process import Result
from dan.program.zone_rules import ZoneRules
from dan.zone.scope_dirs import scope_dirs
from landing_cases import case


@pytest.mark.parametrize("output,content,kind,jin,expected", [
    pytest.param("line", "def test_app(): pass\n", "tests", 0, 3, id="line-with-zit"),
    pytest.param("summary", "def test_app(): pass\n", "tests", 0, 3, id="summary-with-zit"),
    pytest.param("line", None, "tests", 0, 0, id="line-without-zit"),
    pytest.param("summary", None, "tests", 0, 0, id="summary-without-zit"),
    pytest.param("pass", "def test_app(): pass\n", "tests", 0, 0, id="pass-summary"),
    pytest.param("line", "def rit_case(): pass\n", "rits", 0, 3, id="rit-word-start"),
    pytest.param("line", "def test_app(): pass\ninherit_x = 1\n", "rits", 0, 0, id="rit-not-word-start"),
    pytest.param("line", "def test_app(): pass\n", "tests", 2, 0, id="jin-proof-skips-steps"),
])
def test_cmd_g7_run(case, capsys, output, content, kind, jin, expected):
    ports, team = case
    team.m["land"].update({"jin": jin, "rit_selector": "rit_", "test_globs": ["**/test_*.py"]})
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
    ports.files.write_text(record, json.dumps({"result": "NO TESTS" if output == "summary" else "PASS"}))
    text = {"line": "test-one: app: no tests\n",
            "summary": f"zone-test: NO TESTS (exit 0); record {record}\n",
            "pass": f"zone-test: PASS (exit 0); record {record}\n"}[output]
    runs = []
    ports.proc.programs["/bin/sh"] = lambda invocation: (runs.append(invocation) or 0, Result(0, text.encode()))
    ports.proc.programs["git"] = lambda invocation: (0, Result(0, b"tip\n"))
    step = f"{kind} app (app)"
    landing = team.dir / LANDING_FILE
    team.save_record(landing, {"time": "t", "base": "origin", "position": "tip",
                               "g7": [{"step": step, "command": "run-one"}]})
    with pytest.raises(SystemExit) as stopped:
        g7.cmd_g7_run(ports, team, None)
    assert stopped.value.code == expected
    saved = json.loads(ports.files.read_text(landing))
    if jin == 2:
        assert not runs
        assert [call[2] for call in ports.jin.calls] == ["rit"]
    else:
        assert [entry["step"] for entry in saved["g7_failures"]] == ([step] if expected == 3 else [])
        if expected == 3:
            assert path in capsys.readouterr().out


def test_rerun_g7_steps(case):
    ports, team = case
    team.m["land"].update({"jin": 0, "test_globs": ["**/test_*.py"]})
    team.zones = {"app": ["app"]}
    team.m["lanes"] = [{"name": "app", "path": "app"}]
    folder = team.root / INTEGRATION_FOLDER
    path = "app/tests/integration/test_app.py"
    ports.files.ensure_folder((folder / path).parent)
    ports.files.write_text(folder / path, "def test_app(): pass\n")
    ports.tree_files = lambda team, folder: [path]
    ports.zone_integration_tests = partial(zone_integration_tests, ports)
    ports.serial_results = serial_results
    ports.proc.programs["/bin/sh"] = lambda invocation: (
        0, Result(0) if invocation.argv[1] == "-n" else Result(0, b"test-one: app: no tests\n"))
    step = "tests app (app)"
    entry = {"step": step, "check": None, "tests": []}
    assert rerun_g7_steps(ports, team, folder, {"g7": [{"step": step, "command": "run-one"}]}, [entry]) == [entry]


def test_g7_commands_loose_owned_root(case):
    ports, team = case
    owns = ["src", "zone/tests/hook_cases", "zone/tests/integration/test_*_hook.py"]
    team.m = {"land": {"enabled": True, "jin": 0, "check": ""}, "env": {"CODETEAM_KINDS_BY_NAME": "1"},
              "lanes": [{"name": "app", "path": ".", "owns": owns}]}
    team.zones = {"app": owns}
    zone = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone))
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
