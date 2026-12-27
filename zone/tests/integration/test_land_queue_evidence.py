# codechi:test zit
"""Commit evidence, recheck result rows and the warm checkout use only explicit dependencies."""
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.integration.zone_steps import zone_steps
from dan.landing.queue.units import commit_record, current_units
from dan.landing.recheck.findings import recheck_findings
from dan.landing.recheck.journal import pending_recheck
from dan.landing.recheck.results import (
    integration_result,
    itest_checkout,
    recheck_steps,
)
from dan.model.process import Result
from dan.landing.queue import units as queue_units
from dan.landing.recheck import results as recheck_results
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports

ROOT = Path("/checkout")


def check_records(keys, record, out):
    ports = queue_ports()
    ports.ccjin_units_proven = Mock(side_effect=AssertionError)
    ports.unit_step_keys = lambda *_: keys
    ports.out = out
    ports.commit_record = record
    return current_units(SimpleNamespace(m={}, c=lambda key, default: default), Path('tree'), 'z', ports=ports)


def test_current_units_unknown_keys():
    record = Mock()
    assert check_records(None, record, Mock(side_effect=AssertionError)) is False
    record.assert_not_called()


def test_current_units_passes_each_key_at_head():
    tree = Path("tree")
    out = Mock(return_value="abc123")
    record = Mock(return_value=0)
    assert check_records(["one A owns=", "lane z"], record, out) is True
    out.assert_called_once_with(tree, "rev-parse", "HEAD")
    assert record.call_args_list == [call(tree, "abc123", "one A owns="), call(tree, "abc123", "lane z")]


def test_current_units_rejects_failed_or_missing():
    for code in (1, 2):
        record = Mock(side_effect=[0, code])
        assert check_records(["one A owns=", "lane z"], record, Mock(return_value="abc123")) is False
        assert record.call_count == 2


def test_commit_record_command():
    tree = Path("tree")
    ports = queue_ports(tree, tool=ROOT / "bin/zone-tool")
    ports.proc.programs[str(ports.zone_tool_path)] = lambda call: (0, Result(2))
    assert commit_record(tree, "abc123", "one A owns=", ports=ports) == 2
    [process] = ports.proc.processes.values()
    assert process.invocation.argv == (str(ROOT / "bin/zone-tool"), "commit-record", "abc123", "--key", "one A owns=")
    assert process.invocation.cwd == str(tree)


def test_pending_recheck():
    assert pending_recheck([{"done": "y"}, {"M": "first"}, {"M": "second"}]) == 1
    assert pending_recheck([{"done": "y"}]) is None
    assert pending_recheck([]) is None


def test_itest_checkout_present_keeps_outputs():
    team = SimpleNamespace(m={}, dir=Path("/land"))
    tree = team.dir / "itest"
    ports = queue_ports(tree)
    ports.files.write_text(tree / "build-output", "keep")
    git = Mock(return_value=SimpleNamespace(returncode=0))
    ports.git = git
    ports.exclude = Mock(side_effect=AssertionError)
    assert itest_checkout(team, 'merge2', ports=ports) == tree
    git.assert_called_once_with(tree, "checkout", "-q", "--detach", "merge2", check=False)
    assert ports.files.read_text(tree / "build-output") == "keep"


def test_recheck_steps_only_type_check_and_integration():
    team, tree = Mock(), Path("tree")
    team.c.side_effect = lambda key, default: default
    team.zones = {"A": ["a"], "B": ["b"]}
    compile_ = Mock(return_value=[("compile A (a)", "check"), ("repo gates", "gates")])
    tests = Mock(side_effect=[[("tests A (a)", "a")], [("tests B (b)", "b")]])
    repo = [("integration tests (tests/integration)", "repo")]
    ports = queue_ports()
    ports.compile_steps = compile_
    ports.zone_integration_steps = tests
    ports.repo_integration_steps = Mock(return_value=repo)
    ports.zone_steps = partial(zone_steps, find_tool=lambda name: (name, []))
    ports.ccjin_g7_steps = Mock()
    ports.rit_roots = Mock()
    ports.test_folders = Mock()
    steps = partial(recheck_steps, ports=ports)
    assert steps(team, tree, ["A", "B"], ["tools/p/a.swift"]) == (
        [("compile A (a)", "check")], [("tests A (a)", "a"), ("tests B (b)", "b"), *repo])
    compile_.assert_called_once_with(team, tree, ["A", "B"])
    # the landing's files reach each zone's tests, for the test roots below a plain owned folder (Q-tooling-roots (c))
    assert tests.call_args_list == [call(team, tree, "A", "land", group="integration", files=["tools/p/a.swift"]),
                                    call(team, tree, "B", "land", group="integration", files=["tools/p/a.swift"])]


def test_integration_result_exact():
    row = {"time": "old", "M": "merge", "wo": "work", "overlapping": ["other"], "zones": ["A"]}
    steps = [{"name": "type check", "outcome": "PASS", "seconds": 1.24, "tail": []},
             {"name": "tests A", "outcome": "HUNG", "seconds": 3.76, "tail": ["x"]}]
    assert integration_result(row, steps, "now") == {"time": "now", "M": "merge", "wo": "work", "overlapping": ["other"],
        "zones": ["A"], "tests": [{"name": "type check", "result": "pass", "seconds": 1.2},
                                    {"name": "tests A", "result": "hung", "seconds": 3.8, "tail": ["x"]}]}


def test_recheck_findings_transitions():
    cases = [
        ("transitions", [{"name": "new", "result": "fail"}, {"name": "old", "result": "hung"},
                         {"name": "fixed", "result": "pass"}, {"name": "new", "result": "fail"},
                         {"name": "old", "result": "fail"}],
         [{"id": "f#1", "test": "old"}, {"id": "f#2", "test": "fixed"}, {"id": "f#3", "test": "absent"}],
         {"open": ["new"], "add": ["f#1"], "close": ["f#2"]}),
        ("skipped-existing", [{"name": "old", "result": "skipped"}], [{"id": "f#1", "test": "old"}],
         {"open": [], "add": [], "close": []}),
        ("skipped-new", [{"name": "new", "result": "skipped"}], [], {"open": [], "add": [], "close": []}),
    ]
    failed = []
    for name, tests, fixes, expected in cases:
        actual = recheck_findings(tests, fixes)
        if actual != expected:
            failed.append(name)
            print(f"  FAIL {name}: {actual!r} != {expected!r}")
        else:
            print(f"  PASS {name}")
    assert not failed, f"failed rows: {failed}"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_units, 'commit_record', 'out', 'unit_step_keys')
    isolate(monkeypatch, recheck_results, 'compile_steps', 'git', 'repo_integration_steps', 'test_folders', 'zone_integration_steps')
