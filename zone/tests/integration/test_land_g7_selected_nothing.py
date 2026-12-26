# codechi:test zit
import subprocess
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.team import RequestTeam
from dan.integration.rit_roots import rit_roots
from dan.integration.zone_steps import zone_steps
from dan.landing.checks import plan
from dan.landing.checks.selection import zone_integration_tests
from dan.program.zone_rules import ZoneRules
from dan.testing.landing_folders import folder_case
from dan.zone.plan_legs import plan_legs
from dan.zone.scope_dirs import scope_dirs


@pytest.mark.parametrize("content,selector,existing,shared,expected", [
    pytest.param("def test_app(): pass\n", None, False, False, "tests app (no step)", id="zit-no-step"),
    pytest.param(None, None, False, False, None, id="no-zit-no-step"),
    pytest.param("def test_app(): pass\n", None, True, False, None, id="already-has-step"),
    pytest.param("def rit_case(): pass\n", "rit_", False, False, "rits app (no step)", id="rit-word-start"),
    pytest.param("def test_app(): pass\ninherit_x = 1\n", "rit_", False, False, None, id="rit-not-word-start"),
    pytest.param("def test_app(): pass\n", None, False, True, None, id="deduplicated-command"),
])
def test_g7_commands_no_step(tmp_path, content, selector, existing, shared, expected):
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
        team.m["land"]["rit_selector"] = selector
    if shared:
        team.zones["other"] = owns
        team.m["lanes"].insert(0, {"name": "other", "owns": owns})
        team.m["land"]["contracts"]["README.md"] = ["other", "app"]
    file = "app/tests/integration/test_app.py"
    if content is not None:
        ports.files.ensure_folder((team.repo / file).parent)
        ports.files.write_text(team.repo / file, content)
    ports.tree_files = lambda team, folder: [file] if content is not None else []
    ports.zone_integration_tests = partial(zone_integration_tests, ports)
    zone = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone),
                                              plan_legs=partial(plan_legs, ports=zone))
    ports.zone_steps = partial(zone_steps, find_tool=ports.find_tool)
    ports.rit_roots = partial(rit_roots, files=ports.files)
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
        assert file in result.stdout + result.stderr
