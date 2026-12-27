# codechi:test zit

import shlex
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.team import RequestTeam
from dan.integration.loose_owned import loose_owned_tests
from dan.integration.rit_roots import rit_roots
from dan.integration.zone_steps import zone_steps
from dan.landing.checks.plan import g7_test_commands
from dan.landing.checks.selection import tree_files
from dan.landing.folders.validation import zone_zit_steps
from dan.landing.recheck import results
from dan.program.zone_rules import ZoneRules
from dan.testing.landing_folders import folder_case
from dan.zone.scope_dirs import scope_dirs


@pytest.fixture
def case(request):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    scenario = request.param
    if scenario == "app":
        zone_name = "app"
        owns = ["src", "zone/tests/hook_cases", "zone/tests/integration/test_*_hook.py"]
        files = {"src/hook.py": "value = 1\n", "zone/tests/hook_cases/input.json": "{}\n",
                 "zone/tests/integration/test_sample_hook.py": "def test_hook(): pass\n"}
    elif scenario == "loop":
        zone_name = "loop"
        owns = ["v2/tests/loop_support.py", "v2/tests/fixtures/codex", "lib/dan/scheduler",
                "lib/dan/testing/scheduler*.py", "v2/[!ct]*", "v2/codeteam2/[!d]*", "v2/tests/conftest.py",
                "v2/tests/integration/test_scheduler_*", "v2/tests/integration/test_team_*",
                "v2/tests/test_check_agents_resume.py"]
        files = {"v2/tests/fixtures/codex/sample.json": "{}\n", "lib/dan/scheduler/wake.py": "value = 1\n",
                 "v2/tests/integration/test_scheduler_wake.py": "def test_wake(): pass\n",
                 "v2/tests/test_check_agents_resume.py": "def test_resume(): pass\n"}
    elif scenario in ("crate", "unowned"):
        zone_name = "app"
        owns = ["crate"] if scenario == "crate" else ["src"]
        files = {"crate/Cargo.toml": "[package]\nname = 'crate'\nversion = '0.1.0'\n",
                 "crate/tests/integration/test_example.py": "def test_example(): pass\n"}
    else:
        zone_name = "app"
        owns = ["src", "zone/tests/integration/unit/test_*.py"]
        files = {"src/x.py": "value = 1\n", "zone/tests/integration/unit/test_a.py": "def test_a(): pass\n"}
    team.m = {"land": {"jin": 0, "test_globs": ["**/test_*.py"]}, "env": {},
              "lanes": [{"name": zone_name, "path": ".", "owns": owns}]}
    team.zones = {zone_name: owns}
    zone = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={})
    ports.zone_ports = lambda: zone
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone))
    ports.loose_owned_tests = partial(loose_owned_tests, ports=ports)
    ports.rit_roots = partial(rit_roots, files=ports.files)
    ports.zone_steps = partial(zone_steps, find_tool=ports.find_tool)
    ports.zone_tool_path = ports.here / "zone-tool"
    ports.history = SimpleNamespace(file_list=lambda folder, revision: list(files))
    ports.git_index = SimpleNamespace(files=lambda repo, paths=(), literal=False: [
        name for name in files if any(name == p or name.startswith(f"{p}/") for p in paths)])
    ports.tree_files = partial(tree_files, ports)
    for name, content in files.items():
        target = team.repo / name
        ports.files.ensure_folder(target.parent)
        ports.files.write_text(target, content)
    return ports, team, "orc" if scenario == "unowned" else zone_name


def assert_root_run(steps, zone):
    assert [name for name, _ in steps] == [f"tests {zone} (.)"]
    tokens = shlex.split(steps[0][1])
    assert {"zone-test-one", "DIR=.", "CODETEAM_KINDS_BY_NAME=1"} <= set(tokens)
    assert "ZONE_TEST_ONE_NO_FANOUT=1" not in tokens
    assert "DIR=v2/tests/fixtures/codex" not in tokens
    assert "DIR=zone/tests/hook_cases" not in tokens


@pytest.mark.parametrize("case,changed", [
    ("app", "src/hook.py"),
    ("loop", "v2/tests/fixtures/codex/sample.json"),
    ("loop", "lib/dan/scheduler/wake.py"),
], indirect=["case"], ids=["app", "loop-fixture", "loop-scheduler"])
def test_g7_test_commands(case, changed):
    ports, team, zone = case
    steps = g7_test_commands(ports, team, team.repo, [zone], [changed])
    assert_root_run([(step["step"], step["command"]) for step in steps], zone)


@pytest.mark.parametrize("case,changed", [
    ("app", "src/hook.py"),
    ("loop", "v2/tests/fixtures/codex/sample.json"),
    ("loop", "lib/dan/scheduler/wake.py"),
    ("stepless", "src/x.py"),
], indirect=["case"], ids=["app", "loop-fixture", "loop-scheduler", "no-step"])
def test_recheck_steps(case, monkeypatch, changed):
    ports, team, zone = case
    monkeypatch.setattr(results, "compile_steps", lambda *args, **kwargs: [])
    monkeypatch.setattr(results, "repo_integration_steps", lambda *args, **kwargs: [])
    _, steps = results.recheck_steps(team, team.repo, [zone], [changed], ports=ports)
    if changed == "src/x.py":
        assert [name for name, _ in steps] == ["tests app (no step)"]
        assert "zone/tests/integration/unit/test_a.py" in steps[0][1]
        assert "exit 1" in steps[0][1]
    else:
        assert_root_run(steps, zone)


@pytest.mark.parametrize("case,flag", [("app", None), ("loop", None), ("crate", True), ("unowned", False)],
                         indirect=["case"], ids=["app", "loop", "crate", "unowned"])
def test_zone_zit_steps(case, flag):
    ports, team, zone = case
    steps = zone_zit_steps(ports, team, team.repo, zone)
    if flag is None:
        assert_root_run(steps, zone)
    else:
        assert [name for name, _ in steps] == [f"tests {zone} (crate)"]
        assert all(("ZONE_TEST_ONE_NO_FANOUT=1" in shlex.split(command)) == flag for _, command in steps)
