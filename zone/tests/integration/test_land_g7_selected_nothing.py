# codechi:test zit
import subprocess
from functools import partial
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.team import RequestTeam
from dan.integration.zone_steps import zone_steps
from dan.landing.checks import plan
from dan.landing.checks.selection import zone_integration_tests
from dan.program.zone_rules import ZoneRules
from dan.testing.landing_folders import folder_case
from dan.zone.plan_legs import plan_legs
from dan.zone.scope_dirs import scope_dirs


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
    zone = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone),
                                              plan_legs=partial(plan_legs, ports=zone))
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
