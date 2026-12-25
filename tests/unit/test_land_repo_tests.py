# codechi:test zit
import os
from functools import partial
from pathlib import Path
import shlex
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.failures.integration import step_failed
from dan.landing.landing.steps import step_results
from dan.landing.queue.plan import repo_integration_steps, repo_test_steps
from dan.landing.queue.timing import stage2_record
from dan.program.landing import landing_ports
from dan.program.zone_rules import ZoneRules
from dan.review.attribution import COULD_NOT_RUN
from dan.testing.landing_queue import queue_ports
from dan.zone.plan_legs import plan_legs
from landing_cases import assert_slot_command


def _bind_zone_tool(ports):
    ports.zone_tool = lambda: SimpleNamespace(
        plan_legs=partial(plan_legs, ports=SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files)))
    )


@pytest.mark.parametrize("folder_name,files,group,cls,tool,expected", [
    pytest.param("missing", None, "unit", "land", "/zt", [], id="missing"),
    pytest.param("suite", ["conftest.py", "__init__.py", "notes.txt"], "unit", "land", "/zt", [], id="nothing-runnable"),
    pytest.param("suite", ["sub/test_nested.py"], "unit", "land", "/zt", [
        ("unit tests (suite)", "/zt job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite || rc=1; exit $rc'")
    ], id="nested-unit"),
    pytest.param("tests/unit", ["z.sh", "a.py", "conftest.py", "__init__.py"], "unit", "full", "/zt", [
        ("unit tests (tests/unit)", "/zt job submit --class full --wait 0 --key 'repo tests/unit test-group=unit' -- sh -c 'rc=0; python3 tests/unit/a.py || rc=1; sh tests/unit/z.sh || rc=1; exit $rc'")
    ], id="scripts"),
    pytest.param("suite", ["test_one.py", "other_test.py", "conftest.py", "__init__.py"], "unit", "land", "/zt", [
        ("unit tests (suite)", "/zt job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite || rc=1; exit $rc'")
    ], id="pytest"),
    pytest.param("tests/unit", ["test_one.py", "check.sh", "a.py", "conftest.py", "sub/x.py"], "unit", "land", "/zt", [
        ("unit tests (tests/unit)", "/zt job submit --class land --wait 0 --key 'repo tests/unit test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q tests/unit || rc=1; python3 tests/unit/a.py || rc=1; sh tests/unit/check.sh || rc=1; exit $rc'")
    ], id="mixed"),
    pytest.param("my suite/tests/unit", ["test_one.py", "check me.sh"], "unit", "full", "/zone tool", [
        ("unit tests (my suite/tests/unit)", """'/zone tool' job submit --class full --wait 0 --key 'repo my suite/tests/unit test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q '"'"'my suite/tests/unit'"'"' || rc=1; sh '"'"'my suite/tests/unit/check me.sh'"'"' || rc=1; exit $rc'""")
    ], id="shell-quoted"),
    pytest.param("tests/integration", [("check_x.py", "def test_a():\n    assert True\n")], "integration", "land", "/zt", [
        ("integration tests (tests/integration)", "/zt job submit --class land --wait 0 --key 'repo tests/integration test-group=integration' -- sh -c 'rc=0; python3 -m pytest -q tests/integration/check_x.py || rc=1; exit $rc'")
    ], id="nontest-named-pytest-file"),
    pytest.param("tests/integration", [("check_x.py", "def test_a():\n    assert True\n"), "test_t.py"], "integration", "land", "/zt", [
        ("integration tests (tests/integration)", "/zt job submit --class land --wait 0 --key 'repo tests/integration test-group=integration' -- sh -c 'rc=0; python3 -m pytest -q tests/integration/check_x.py tests/integration/test_t.py || rc=1; exit $rc'")
    ], id="nontest-named-beside-test-files"),
    pytest.param("tests/integration", ["run.sh", ("a.py", "print(1)\n")], "integration", "land", "/zt", [
        ("integration tests (tests/integration)", "/zt job submit --class land --wait 0 --key 'repo tests/integration test-group=integration' -- sh -c 'rc=0; python3 tests/integration/a.py || rc=1; exit $rc'")
    ], id="manual-runner-skipped"),
    pytest.param("suite", ["a.py", "z.sh"], "unit", "land", "/zt", [], id="scripts-outside-repo-test-folder"),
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
    _bind_zone_tool(ports)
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
    _bind_zone_tool(ports)
    ports.files.write_text(tree / "tests/integration/check.sh", "")
    ports.here = Path("/tools")
    (name, command), = repo_integration_steps(tree, 'tests/integration', 'land', '/zt', ports=ports)
    assert name == 'integration tests (tests/integration)'
    assert_slot_command(command, ports.here / "codeteam-slot", "/zt job submit --class land --wait 0 --key 'repo tests/integration test-group=integration' -- sh -c 'rc=0; sh tests/integration/check.sh || rc=1; exit $rc'", "land")


@pytest.mark.parametrize("mode,reason,started", [
    pytest.param("fault", "ccdan slot: queue unavailable", False, id="stand-in-queue-fault"),
    pytest.param("child", None, True, id="stand-in-child-exit"),
    pytest.param("deadline", "ccdan slot: deadline passed; late grant settled", False, id="stand-in-late-grant"),
    pytest.param("reap", "ccdan slot: ARGV started and was stopped by the runner's reap", True, id="stand-in-reap"),
])
def test_step_results_combined_tests_with_slot_stand_in(tmp_path, mode, reason, started):
    suite = tmp_path / "tests/unit"
    suite.mkdir(parents=True)
    marker = tmp_path / "child-ran"
    (suite / "check.sh").write_text("exit 1\n")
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
    steps = repo_test_steps(tmp_path, "tests/unit", "unit", "land", "/bin/sh", ports=ports)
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
