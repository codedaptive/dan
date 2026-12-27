# codechi:test zit
from functools import partial
from pathlib import Path
from unittest.mock import ANY, Mock, call

import pytest
from dan.integration.zone_steps import zone_steps
from dan.landing.queue.plan import repo_integration_steps, repo_test_steps
from dan.landing.queue.steps import check_integration
from dan.landing.recheck.results import recheck_steps
from dan.landing.queue import steps as queue_steps
from dan.landing.recheck import results as recheck_results
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports

ROOT = Path("/checkout")


def make_team(config=None):
    team = Mock()
    team.cfg = config or {}
    team.c.side_effect = lambda key, default: team.cfg.get(key, default)
    team.zones = {"A": ["a"], "B": ["b"]}
    return team


@pytest.mark.parametrize("folder_name,files,cls,tool,env,expected", [
    pytest.param("missing", None, "land", "/zt", {}, [], id="missing"),
    pytest.param("suite", ["conftest.py", "__init__.py", "notes.txt", "sub/test_nested.py"], "land", "/zt", {}, [], id="nothing-runnable"),
    pytest.param("tests/unit", {"z.sh": "", "a.py": "if __name__ == '__main__':\n    pass\n", "conftest.py": "", "__init__.py": ""}, "full", "/zt", {}, [
        ("unit tests (tests/unit)", "/zt job submit --class full --wait 0 --key 'repo tests/unit test-group=unit' -- sh -c 'rc=0; /opt/homebrew/bin/python3 tests/unit/a.py || rc=1; sh tests/unit/z.sh || rc=1; exit $rc'")
    ], id="scripts"),
    pytest.param("suite", ["test_one.py", "other_test.py", "conftest.py", "__init__.py"], "land", "/zt", {}, [
        ("unit tests (suite)", "/zt job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; /opt/homebrew/bin/python3 -m pytest -q suite || rc=1; exit $rc'")
    ], id="pytest"),
    pytest.param("tests/unit", {"test_one.py": "", "run.sh": "", "a.py": "if __name__ == '__main__':\n    pass\n", "conftest.py": "", "sub/x.py": ""}, "land", "/zt", {}, [
        ("unit tests (tests/unit)", "/zt job submit --class land --wait 0 --key 'repo tests/unit test-group=unit' -- sh -c 'rc=0; /opt/homebrew/bin/python3 -m pytest -q tests/unit || rc=1; /opt/homebrew/bin/python3 tests/unit/a.py || rc=1; sh tests/unit/run.sh || rc=1; exit $rc'")
    ], id="mixed"),
    pytest.param("my suite", ["test_one.py", "run me.sh"], "full", "/zone tool", {}, [
        ("unit tests (my suite)", """'/zone tool' job submit --class full --wait 0 --key 'repo my suite test-group=unit' -- sh -c 'rc=0; /opt/homebrew/bin/python3 -m pytest -q '"'"'my suite'"'"' || rc=1; sh '"'"'my suite/run me.sh'"'"' || rc=1; exit $rc'""")
    ], id="shell-quoted"),
    pytest.param("tests/unit", {"test_one.py": "", "a.py": "if __name__ == '__main__':\n    pass\n"}, "land", "/zt", {"ZONE_PYTHON": "/opt/lab py/bin/python3"}, [
        ("unit tests (tests/unit)", """/zt job submit --class land --wait 0 --key 'repo tests/unit test-group=unit' -- sh -c 'rc=0; '"'"'/opt/lab py/bin/python3'"'"' -m pytest -q tests/unit || rc=1; '"'"'/opt/lab py/bin/python3'"'"' tests/unit/a.py || rc=1; exit $rc'""")
    ], id="python-path-with-space"),
    pytest.param("tests/unit", {"helper.py": "X = 1\n"}, "land", "/zt", {}, [], id="helper-only"),
    pytest.param("tests/unit", {"test_one.py": "def test_a():\n    assert True\n", "helper.py": "X = 1\n"}, "land", "/zt", {}, [
        ("unit tests (tests/unit)", "/zt job submit --class land --wait 0 --key 'repo tests/unit test-group=unit' -- sh -c 'rc=0; /opt/homebrew/bin/python3 -m pytest -q tests/unit || rc=1; exit $rc'")
    ], id="helper-beside-test"),
    pytest.param("tests/unit", {"check_one.py": "def test_a():\n    assert True\n"}, "land", "/zt", {}, [
        ("unit tests (tests/unit)", "/zt job submit --class land --wait 0 --key 'repo tests/unit test-group=unit' -- sh -c 'rc=0; /opt/homebrew/bin/python3 -m pytest -q tests/unit/check_one.py || rc=1; exit $rc'")
    ], id="test-functions-not-named"),
])
def test_repo_test_steps(folder_name, files, cls, tool, env, expected):
    tmp_path = Path("/tree")
    ports = queue_ports(tmp_path)
    ports.environment = lambda: env
    if files is not None:
        folder = tmp_path / folder_name
        ports.files.ensure_folder(folder)
        for name in files:
            path = folder / name
            ports.files.ensure_folder(path.parent)
            ports.files.write_text(path, files[name] if isinstance(files, dict) else "")
    ports.reaching_tests = Mock(side_effect=AssertionError)
    assert repo_test_steps(tmp_path, folder_name, 'unit', cls, tool, ports=ports) == expected


@pytest.mark.parametrize("folder,name,content,env,inner", [
    pytest.param("suite", "run.sh", "", {}, "sh suite/run.sh", id="shell"),
    pytest.param("tests/integration", "a.py", "if __name__ == '__main__':\n    pass\n", {}, "/opt/homebrew/bin/python3 tests/integration/a.py", id="python-default"),
    pytest.param("tests/integration", "a.py", "if __name__ == '__main__':\n    pass\n", {"ZONE_PYTHON": "/opt/lab py/bin/python3"}, """'"'"'/opt/lab py/bin/python3'"'"' tests/integration/a.py""",
                 id="python-path-with-space"),
])
def test_b_integration_name_and_key(folder, name, content, env, inner):
    tree = Path("/tree")
    ports = queue_ports(tree / folder)
    ports.environment = lambda: env
    ports.files.write_text(tree / folder / name, content)
    assert repo_integration_steps(tree, folder, 'land', '/zt', ports=ports) == [(f'integration tests ({folder})', f"/zt job submit --class land --wait 0 --key 'repo {folder} test-group=integration' -- sh -c 'rc=0; {inner} || rc=1; exit $rc'")]


@pytest.fixture
def stage2():
    team = make_team({"unit_tests": "custom/unit"})
    rec = {"tree": "tree", "files": ["a/file.py"]}
    repo_unit, repo_integration = Mock(return_value=[("repo unit", "run unit")]), Mock()
    def plan(tree, folder, group, cls, tool):
        return {"unit": repo_unit, "integration": repo_integration}[group](tree, folder, group, cls, tool)

    run = Mock(return_value=(True, []))
    ports = queue_ports(tool=ROOT / "bin/zone-tool")
    ports.changed_tracked = lambda _: set()
    ports.made_stale = lambda *_: []
    ports.no_check_judge = Mock()
    ports.tree_files = Mock()
    ports.run_steps = run
    ports.restore_build_changes = lambda *_: []
    ports.team_env = lambda t, group: {'group': group}
    ports.compile_steps = lambda *_: [('compile', 'check')]
    ports.reach = lambda *a, **k: ['A', 'B']
    ports.repo_test_steps = plan
    ports.zone_tests = Mock(side_effect=AssertionError)
    check = partial(check_integration, ports=ports)
    return team, rec, repo_unit, repo_integration, run, check


def test_c_d_stage2_uses_configured_unit_folder_and_batches_in_order(stage2):
    team, rec, repo_unit, repo_integration, run, check = stage2
    assert check(team, rec, False) == ["A", "B"]
    repo_unit.assert_called_once_with("tree", "custom/unit", "unit", "land", str(ROOT / "bin" / "zone-tool"))
    repo_integration.assert_not_called()
    assert run.call_args_list == [
        call("tree", [("compile", "check")], {"group": "integration"}, team=team, concurrent=False, on_result=ANY),
        call("tree", [("repo unit", "run unit")], {"group": "unit"}, team=team, concurrent=True, on_result=ANY),
    ]


def test_c_stage2_defaults_to_tests_unit(stage2):
    team, rec, repo_unit, _, _, check = stage2
    team.cfg.clear()
    check(team, rec, False)
    repo_unit.assert_called_once_with("tree", "tests/unit", "unit", "land", str(ROOT / "bin" / "zone-tool"))


def test_d_unit_failure_exits_gate_before_integration(stage2):
    team, rec, _, repo_integration, run, check = stage2
    run.side_effect = [(True, []), (False, ["FAIL unit"]), (True, [])]
    with pytest.raises(SystemExit) as exc:
        check(team, rec, False)
    assert exc.value.code == 3
    assert run.call_args_list == [
        call("tree", [("compile", "check")], {"group": "integration"}, team=team, concurrent=False, on_result=ANY),
        call("tree", [("repo unit", "run unit")], {"group": "unit"}, team=team, concurrent=True, on_result=ANY),
    ]
    repo_integration.assert_not_called()


def test_d_empty_unit_steps_skip_unit_batch(stage2):
    team, rec, repo_unit, _, run, check = stage2
    repo_unit.return_value = []
    assert check(team, rec, False) == ["A", "B"]
    repo_unit.assert_called_once_with("tree", "custom/unit", "unit", "land", str(ROOT / "bin" / "zone-tool"))
    assert run.call_args_list == [
        call("tree", [("compile", "check")], {"group": "integration"}, team=team, concurrent=False, on_result=ANY),
    ]


def test_d_docs_only_runs_no_batches(stage2):
    team, rec, repo_unit, repo_integration, run, check = stage2
    assert check(team, rec, True) == []
    repo_unit.assert_not_called()
    repo_integration.assert_not_called()
    run.assert_not_called()


def test_f_recheck_never_requests_repo_unit_group():
    team = make_team()
    tree = Path("/fake-tree")
    repo = Mock(return_value=[("repo integration", "run repo")])
    ports = queue_ports(tool=ROOT / "bin/zone-tool")
    ports.compile_steps = lambda *_: [('compile', 'check'), ('repo gates', 'gate')]
    ports.zone_integration_steps = lambda *a, **k: [('tests A (a)', 'run zone')]
    ports.repo_integration_steps = lambda tree, folder, cls, tool: repo(tree, folder, 'integration', cls, tool)
    ports.zone_steps = partial(zone_steps, find_tool=lambda name: (name, []))
    ports.ccjin_g7_steps = Mock()
    ports.rit_roots = Mock()
    ports.test_folders = Mock()
    result = recheck_steps(team, tree, ['A'], ports=ports)
    assert result == ([("compile", "check")], [("tests A (a)", "run zone"), ("repo integration", "run repo")])
    repo.assert_called_once_with(tree, "tests/integration", "integration", "land", str(ROOT / "bin" / "zone-tool"))


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_steps, 'changed_tracked', 'compile_steps', 'made_stale', 'no_check_judge', 'reach', 'repo_test_steps', 'restore_build_changes', 'run_steps', 'team_env', 'zone_tests')
    isolate(monkeypatch, recheck_results, 'compile_steps', 'repo_integration_steps', 'test_folders', 'zone_integration_steps')
