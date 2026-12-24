# codechi:test zit
from functools import partial
import os
from pathlib import Path
import shlex
from unittest.mock import ANY, Mock, call

import pytest
from dan.failures.integration import step_failed
from dan.integration.zone_steps import zone_steps
from dan.landing.landing.steps import step_results
from dan.landing.queue.plan import repo_integration_steps, repo_test_steps
from dan.landing.queue.steps import check_integration
from dan.landing.queue.timing import stage2_record
from dan.program.landing import landing_ports
from dan.review.attribution import COULD_NOT_RUN
from dan.landing.recheck.results import recheck_steps
from dan.landing.queue import steps as queue_steps
from dan.landing.recheck import results as recheck_results
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports
from landing_cases import assert_slot_command

ROOT = Path("/checkout")


def make_team(config=None):
    team = Mock()
    team.cfg = config or {}
    team.c.side_effect = lambda key, default: team.cfg.get(key, default)
    team.zones = {"A": ["a"], "B": ["b"]}
    return team


@pytest.mark.parametrize("folder_name,files,group,cls,tool,expected", [
    pytest.param("missing", None, "unit", "land", "/zt", [], id="missing"),
    pytest.param("suite", ["conftest.py", "__init__.py", "notes.txt"], "unit", "land", "/zt", [], id="nothing-runnable"),
    pytest.param("suite", ["sub/test_nested.py"], "unit", "land", "/zt", [
        ("unit tests (suite)", "/zt job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite || rc=1; exit $rc'")
    ], id="nested-unit"),
    pytest.param("suite", ["z.sh", "a.py", "conftest.py", "__init__.py"], "unit", "full", "/zt", [
        ("unit tests (suite)", "/zt job submit --class full --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 suite/a.py || rc=1; sh suite/z.sh || rc=1; exit $rc'")
    ], id="scripts"),
    pytest.param("suite", ["test_one.py", "other_test.py", "conftest.py", "__init__.py"], "unit", "land", "/zt", [
        ("unit tests (suite)", "/zt job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite || rc=1; exit $rc'")
    ], id="pytest"),
    pytest.param("suite", ["test_one.py", "run.sh", "a.py", "conftest.py", "sub/x.py"], "unit", "land", "/zt", [
        ("unit tests (suite)", "/zt job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite || rc=1; python3 suite/a.py || rc=1; sh suite/run.sh || rc=1; exit $rc'")
    ], id="mixed"),
    pytest.param("my suite", ["test_one.py", "run me.sh"], "unit", "full", "/zone tool", [
        ("unit tests (my suite)", """'/zone tool' job submit --class full --wait 0 --key 'repo my suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q '"'"'my suite'"'"' || rc=1; sh '"'"'my suite/run me.sh'"'"' || rc=1; exit $rc'""")
    ], id="shell-quoted"),
    pytest.param("tests", ["unit/test_a.py", "integration/test_b.py"], "integration", "land", "/zt", [
        ("integration tests (tests)", "/zt job submit --class land --wait 0 --key 'repo tests test-group=integration' -- sh -c 'rc=0; python3 -m pytest -q tests/integration/test_b.py || rc=1; exit $rc'")
    ], id="integration-skips-unit"),
    pytest.param("tests", ["unit/test_a.py", "integration/test_b.py"], "unit", "land", "/zt", [
        ("unit tests (tests)", "/zt job submit --class land --wait 0 --key 'repo tests test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q tests/unit/test_a.py || rc=1; exit $rc'")
    ], id="unit-skips-integration"),
    pytest.param("suite", ["test_x.py", "integration/test_y.py"], "unit", "land", "/zt", [
        ("unit tests (suite)", "/zt job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite/test_x.py || rc=1; exit $rc'")
    ], id="ungrouped-is-unit"),
    pytest.param("tests/unit", [("test_m.py", "import pytest\npytestmark = pytest.mark.integration\n")], "integration", "land", "/zt", [], id="marker-does-not-move"),
    pytest.param("suite", ["test_a.py", "integration/test_i.py", ".hidden/test_h.py", "node_modules/test_n.py"], "unit", "land", "/zt", [
        ("unit tests (suite)", "/zt job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite/test_a.py || rc=1; exit $rc'")
    ], id="skips-pruned-folders"),
    pytest.param("suite", ["build/test_b.py", "dist/test_d.py", "venv/test_v.py"], "unit", "land", "/zt", [], id="skips-build-dist-venv"),
])
def test_repo_test_steps(folder_name, files, group, cls, tool, expected):
    tmp_path = Path("/tree")
    ports = queue_ports(tmp_path)
    ports.here = Path("/tools")
    if files is not None:
        folder = tmp_path / folder_name
        ports.files.ensure_folder(folder)
        for item in files:
            name, text = item if isinstance(item, tuple) else (item, "")
            path = folder / name
            ports.files.ensure_folder(path.parent)
            ports.files.write_text(path, text)
    ports.reaching_tests = Mock(side_effect=AssertionError)
    steps = repo_test_steps(tmp_path, folder_name, group, cls, tool, ports=ports)
    assert [name for name, _ in steps] == [name for name, _ in expected]
    for (_, command), (_, original) in zip(steps, expected):
        assert_slot_command(command, ports.here / "codeteam-slot", original, cls)


def test_b_integration_name_and_key():
    tree = Path("/tree")
    ports = queue_ports(tree / "tests/integration")
    ports.files.write_text(tree / "tests/integration/run.sh", "")
    ports.here = Path("/tools")
    (name, command), = repo_integration_steps(tree, 'tests/integration', 'land', '/zt', ports=ports)
    assert name == 'integration tests (tests/integration)'
    assert_slot_command(command, ports.here / "codeteam-slot", "/zt job submit --class land --wait 0 --key 'repo tests/integration test-group=integration' -- sh -c 'rc=0; sh tests/integration/run.sh || rc=1; exit $rc'", "land")


@pytest.mark.parametrize("mode,reason,started", [
    pytest.param("fault", "ccdan slot: queue unavailable", False, id="stand-in-queue-fault"),
    pytest.param("child", None, True, id="stand-in-child-exit"),
    pytest.param("deadline", "ccdan slot: deadline passed; late grant settled", False, id="stand-in-late-grant"),
    pytest.param("reap", "ccdan slot: ARGV started and was stopped by the runner's reap", True, id="stand-in-reap"),
])
def test_step_results_combined_tests_with_slot_stand_in(tmp_path, mode, reason, started):
    suite = tmp_path / "suite"
    suite.mkdir()
    marker = tmp_path / "child-ran"
    (suite / "run.sh").write_text("exit 1\n")
    (tmp_path / "job").write_text(f"touch {shlex.quote(str(marker))}\n"
                                  + ("echo 'ccdan slot: child message' >&2\n" if mode == "child" else "")
                                  + "exit 2\n")
    slot = tmp_path / "codeteam-slot"
    script = {'child': 'shift 2\nexec "$@"\n', 'reap': 'shift 2\n"$@"\n'}[mode] if started else ''
    if reason:
        script += f"printf '%s\\n' {shlex.quote(reason)} >&2\nexit {4 if mode == 'deadline' else 7}\n"
    slot.write_text("#!/bin/sh\n" + script)
    slot.chmod(0o755)
    ports = landing_ports(tmp_path)
    steps = repo_test_steps(tmp_path, "suite", "unit", "land", "/bin/sh", ports=ports)
    env = {key: value for key, value in os.environ.items() if not key.startswith("CODETEAM_")}
    (result,) = step_results(ports, tmp_path, steps, env)
    (record,) = stage2_record([result])
    assert marker.exists() is started
    if reason:
        assert result["outcome"] == "QUEUE FAULT"
        assert step_failed(result["outcome"])
        detail = "queue fault, started and stopped" if started else "queue fault"
        assert result["tail"][-1] == f"{COULD_NOT_RUN} {detail}: {reason}"
        assert record["result"] == "queue fault"
        if started:
            assert result.get("slot_stopped") is True
            assert record.get("slot_stopped") is True
        else:
            assert "slot_stopped" not in result and "slot_stopped" not in record
    else:
        assert result["outcome"] == "FAIL"
        assert record["result"] == "fail"
        assert "slot_stopped" not in result and "slot_stopped" not in record
        assert "queued" in result and "ran" in result


@pytest.mark.parametrize("text,expected", [
    pytest.param("ccdan land slot: submitted 100\nccdan land slot: started 103\nccdan land slot: finished 108\n",
                 {"queued": 3, "ran": 5}, id="complete"),
    pytest.param("ccdan land slot: started 103\nccdan land slot: finished 108\n", {}, id="missing-submitted"),
    pytest.param("ccdan land slot: submitted 100\nccdan land slot: finished 108\n", {}, id="missing-started"),
    pytest.param("ccdan land slot: submitted 100\nccdan land slot: started 103\n", {}, id="missing-finished"),
])
def test_step_results_slot_stamp_times(tmp_path, text, expected):
    ports = landing_ports(tmp_path)
    (result,) = step_results(ports, tmp_path, [("timing", "printf %s " + shlex.quote(text))], os.environ.copy())
    assert {key: result[key] for key in ("queued", "ran") if key in result} == expected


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
        call("tree", [("compile", "check")], {"group": "integration"}, concurrent=False, on_result=ANY),
        call("tree", [("repo unit", "run unit")], {"group": "unit"}, concurrent=True, on_result=ANY),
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
        call("tree", [("compile", "check")], {"group": "integration"}, concurrent=False, on_result=ANY),
        call("tree", [("repo unit", "run unit")], {"group": "unit"}, concurrent=True, on_result=ANY),
    ]
    repo_integration.assert_not_called()


def test_d_empty_unit_steps_skip_unit_batch(stage2):
    team, rec, repo_unit, _, run, check = stage2
    repo_unit.return_value = []
    assert check(team, rec, False) == ["A", "B"]
    repo_unit.assert_called_once_with("tree", "custom/unit", "unit", "land", str(ROOT / "bin" / "zone-tool"))
    assert run.call_args_list == [
        call("tree", [("compile", "check")], {"group": "integration"}, concurrent=False, on_result=ANY),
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
    ports.zone_tests = lambda *a, **k: [('zone integration', 'run zone')]
    ports.repo_integration_steps = lambda tree, folder, cls, tool: repo(tree, folder, 'integration', cls, tool)
    ports.zone_steps = partial(zone_steps, find_tool=lambda name: (name, []))
    ports.ccjin_g7_steps = Mock()
    ports.rit_roots = Mock()
    ports.test_folders = Mock()
    result = recheck_steps(team, tree, ['A'], ports=ports)
    assert result == ([("compile", "check")], [("zone integration", "run zone"), ("repo integration", "run repo")])
    repo.assert_called_once_with(tree, "tests/integration", "integration", "land", str(ROOT / "bin" / "zone-tool"))


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_steps, 'changed_tracked', 'compile_steps', 'made_stale', 'no_check_judge', 'reach', 'repo_test_steps', 'restore_build_changes', 'run_steps', 'team_env', 'zone_tests')
    isolate(monkeypatch, recheck_results, 'compile_steps', 'repo_integration_steps', 'test_folders', 'zone_tests')
