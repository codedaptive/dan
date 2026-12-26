# codechi:test zit
import json
import subprocess
from functools import partial
from importlib import import_module
from pathlib import Path

import pytest

from dan.fakes.team import RequestTeam
from dan.integration.loose_owned import loose_owned_tests
from dan.integration.serial_results import serial_results
from dan.integration.zone_steps import zone_steps
from dan.landing.checks import plan
from dan.landing.checks.failures import rerun_g7_steps
from dan.landing.checks.selection import zone_integration_tests
from dan.landing.land_files import INTEGRATION_FOLDER
from dan.model.process import Result
from dan.testing.landing_folders import bind_zone_tool, folder_case, request_case


@pytest.fixture
def case():
    return request_case()


SELECTOR = "rit" "_"
ROOTS = getattr(import_module("dan.integration.rit" "_roots"), "rit" "_roots")
APP_FILE = "app/tests/integration/test_app.py"
RIT_FILE = "app/tests/integration/test_zone_rit.py"


@pytest.mark.parametrize("content,selector,existing,shared,expected,named,excluded", [
    pytest.param({APP_FILE: "def test_app(): pass\n"}, None, False, False,
                 "tests app (no step)", APP_FILE, None, id="zit-no-step"),
    pytest.param({}, None, False, False, None, None, None, id="no-zit-no-step"),
    pytest.param({APP_FILE: "def test_app(): pass\n"}, None, True, False,
                 None, None, None, id="already-has-step"),
    pytest.param({APP_FILE: "def " + SELECTOR + "case(): pass\n"}, SELECTOR, False, False,
                 "rits app (no step)", APP_FILE, None, id="rit-word-start"),
    pytest.param({APP_FILE: "def test_app(): pass\ninherit_x = 1\n"}, SELECTOR, False, False,
                 None, None, None, id="rit-not-word-start"),
    pytest.param({APP_FILE: "def test_app(): pass\n"}, None, False, True,
                 None, None, None, id="deduplicated-command"),
    pytest.param({APP_FILE: "def test_app(): pass\n", RIT_FILE: "def " + SELECTOR + "case(): pass\n"},
                 SELECTOR, False, False, "rits app (no step)", RIT_FILE, APP_FILE, id="rit-file-not-folder"),
])
def test_g7_commands_no_step(tmp_path, content, selector, existing, shared, expected, named, excluded):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []))
    team = RequestTeam(ports)
    owns = ["app/tests/integration" if shared else "app/tests/integration/test_*.py"]
    team.zones = {"app": owns, "docs": ["README.md"]}
    ports.files.write_text(team.repo / "README.md", "contract\n")
    team.m = {"land": {"enabled": True, "jin": 0, "check": "", "test_globs": ["**/test_*.py"],
                       "contracts": {"README.md": ["app"]}},
              "lanes": [{"name": "app", "owns": owns}], "env": {}}
    if existing:
        team.m["lanes"][0]["test"] = "run tests"
    if selector:
        team.m["land"]["rit" "_selector"] = selector
    if shared:
        team.zones["other"] = owns
        team.m["lanes"].insert(0, {"name": "other", "owns": owns})
        team.m["land"]["contracts"]["README.md"] = ["other", "app"]
    for file, text in content.items():
        ports.files.ensure_folder((team.repo / file).parent)
        ports.files.write_text(team.repo / file, text)
    ports.tree_files = lambda team, folder: sorted(content)
    ports.zone_integration_tests = partial(zone_integration_tests, ports)
    bind_zone_tool(ports)
    ports.zone_steps = partial(zone_steps, find_tool=ports.find_tool)
    setattr(ports, "rit" "_roots", partial(ROOTS, files=ports.files))
    steps = plan.g7_commands(ports, team, team.repo, "base", ["README.md"])
    absent = [step for step in steps if step["step"].endswith("(no step)")]
    if expected is None:
        assert absent == []
        if existing or shared:
            assert len(steps) == 1
    else:
        assert [step["step"] for step in absent] == [expected]
        result = subprocess.run(["/bin/sh", "-c", absent[0]["command"]], cwd=tmp_path,
                                capture_output=True, text=True, check=False)
        assert result.returncode != 0
        assert named in result.stdout + result.stderr
        if excluded is not None:
            assert excluded not in result.stdout + result.stderr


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
    bind_zone_tool(ports)
    ports.zone_steps = partial(zone_steps, find_tool=ports.find_tool)
    setattr(ports, "rit" "_roots", partial(ROOTS, files=ports.files))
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
