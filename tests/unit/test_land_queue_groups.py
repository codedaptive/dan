# codechi:test zit
"""Stage 2 and recheck rows identify their batch without changing other fields."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.landing.queue.steps import check_integration, stage2_steps
from dan.landing.queue.timing import slow_tests_flag, stage2_record
from dan.landing.recheck.results import integration_result, recheck_result
from dan.landing.queue import steps as queue_steps
from dan.landing.recheck import results as recheck_results
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports


def stamped(batches):
    """A step_results fake: the next batch, each row carrying the group keyword as the real one stamps it."""
    batches = iter(batches)
    return lambda *args, **kw: [row | ({"group": kw["group"]} if "group" in kw else {}) for row in next(batches)]


# Step results with a queue wait or a run time from zone-tool, read by stage2_record (key "step") and integration_result
# (key "name").
QUEUED = [{"name": "zone", "outcome": "PASS", "seconds": 614.04, "queued": 612},
          {"name": "v2", "outcome": "PASS", "seconds": 3.0}]
RAN = [{"name": "job", "outcome": "PASS", "seconds": 20.0, "queued": 12, "ran": 7},
       {"name": "cached", "outcome": "PASS", "seconds": 3.0, "ran": 0},
       {"name": "plain", "outcome": "PASS", "seconds": 2.0}]


@pytest.mark.parametrize("results,kwargs,expected", [
    ([{"name": "one", "outcome": "PASS", "seconds": 1.24, "queued": 2},
      {"name": "two", "outcome": "FAIL", "seconds": 3.16, "stopped_by": "disk"}], {"group": group},
     [{"step": "one", "result": "pass", "seconds": 1.2, "queued": 2, "group": group},
      {"step": "two", "result": "disk", "seconds": 3.2, "group": group}])
    for group in ("unit", "compile")
] + [
    ([{"name": "tests A", "outcome": "PASS", "seconds": 2.4, "start": 100.1, "end": 102.5,
       "records": ["/p/.test-record.json"]}], {},
     [{"step": "tests A", "result": "pass", "seconds": 2.4, "start": 100.1, "end": 102.5,
       "records": ["/p/.test-record.json"]}]),
    ([{"name": "start", "outcome": "PASS", "seconds": 1, "start": 0.0},
      {"name": "end", "outcome": "PASS", "seconds": 1, "end": 0.0}], {},
     [{"step": "start", "result": "pass", "seconds": 1, "start": 0.0},
      {"step": "end", "result": "pass", "seconds": 1, "end": 0.0}]),
    (QUEUED, {}, [{"step": "zone", "result": "pass", "seconds": 614.0, "queued": 612},
                  {"step": "v2", "result": "pass", "seconds": 3.0}]),
    (RAN, {}, [{"step": "job", "result": "pass", "seconds": 20.0, "queued": 12, "ran": 7},
               {"step": "cached", "result": "pass", "seconds": 3.0, "ran": 0},
               {"step": "plain", "result": "pass", "seconds": 2.0}]),
    ([{"name": "compile A", "outcome": "PASS", "seconds": 1.24, "tail": ["noise"]},
      {"name": "tests A", "outcome": "HUNG", "seconds": 2.36, "tail": []}], {},
     [{"step": "compile A", "result": "pass", "seconds": 1.2}, {"step": "tests A", "result": "hung", "seconds": 2.4}]),
    ([{"name": "tests land (x)", "outcome": "PASS", "verdict": "NO TESTS", "seconds": 2.0}], {},
     [{"step": "tests land (x)", "result": "pass", "verdict": "NO TESTS", "seconds": 2.0}]),
], ids=["unit", "compile", "timing-records", "zero-timestamps", "queued", "ran", "hung-no-tail", "no-tests"])
def test_stage2_record(results, kwargs, expected):
    assert stage2_record(results, **kwargs) == expected


def test_check_integration_records_batch_groups_and_keeps_compile_environment():
    team = SimpleNamespace(m={}, c=lambda key, default: default, save_wo=Mock())
    rec = {"wo": "w", "zone": "A", "tree": "tree", "files": ["A/file"]}

    def run(tree, steps, env, **kwargs):
        for name, _ in reversed(steps):
            kwargs["on_result"]({"name": name, "outcome": "PASS", "seconds": 1})
        return True, []

    env = Mock(return_value={})
    ports = queue_ports()
    ports.team_env = env
    ports.run_steps = run
    ports.changed_tracked = lambda _: set()
    ports.restore_build_changes = lambda *_: []
    ports.made_stale = lambda *_: []
    ports.tree_files = Mock()
    ports.no_check_judge = lambda team, zone, files, record: record
    ports.reach = lambda *a, **k: ['A']
    ports.compile_steps = lambda *_: [('compile', 'c')]
    ports.repo_test_steps = lambda *_: [('units', 'u')]
    ports.zone_tests = Mock(side_effect=AssertionError)
    assert check_integration(team, rec, False, ports=ports) == ['A']
    assert rec["stage2"] == [
        {"step": "compile", "result": "pass", "seconds": 1, "group": "compile"},
        {"step": "units", "result": "pass", "seconds": 1, "group": "unit"}]
    assert env.call_args_list == [call(team, "integration"), call(team, "unit")]


def test_stale_lock_row_uses_batch_kind():
    team = SimpleNamespace(save_wo=Mock())
    rec = {"wo": "w", "tree": "tree"}
    ports = queue_ports()
    ports.team_env = lambda *_: {}
    ports.run_steps = lambda *a, **k: (True, [])
    ports.changed_tracked = lambda _: set()
    ports.restore_build_changes = lambda *_: ['Cargo.lock']
    ports.made_stale = lambda *args: args[-1]
    ports.no_check_judge = Mock()
    ports.tree_files = Mock()
    assert not stage2_steps(team, rec, [], 'integration', kind='compile', ports=ports)
    assert rec["stage2"] == [{"step": "committed lock files current", "result": "fail", "seconds": 0.0,
                               "group": "compile"}]


@pytest.mark.parametrize("results,expected", [
    ([{"name": "compile", "outcome": "PASS", "seconds": 1.24, "group": "compile"},
      {"name": "legacy", "outcome": "FAIL", "seconds": 2, "tail": ["bad"]}],
     [{"name": "compile", "result": "pass", "seconds": 1.2, "group": "compile"},
      {"name": "legacy", "result": "fail", "seconds": 2, "tail": ["bad"]}]),
    ([{"name": "tests A", "outcome": "PASS", "seconds": 2.4, "start": 100.1, "end": 102.5}],
     [{"name": "tests A", "result": "pass", "seconds": 2.4, "start": 100.1, "end": 102.5}]),
    (QUEUED, [{"name": "zone", "result": "pass", "seconds": 614.0, "queued": 612},
              {"name": "v2", "result": "pass", "seconds": 3.0}]),
    (RAN, [{"name": "job", "result": "pass", "seconds": 20.0, "queued": 12, "ran": 7},
           {"name": "cached", "result": "pass", "seconds": 3.0, "ran": 0},
           {"name": "plain", "result": "pass", "seconds": 2.0}]),
    ([{"name": "skip", "outcome": "SKIPPED", "seconds": 1, "tail": ["noise"],
       "log": "logfile", "failing": ["test_x"]}],
     [{"name": "skip", "result": "skipped", "seconds": 1}]),
    ([{"name": "tests land (x)", "outcome": "PASS", "verdict": "NO TESTS", "seconds": 2.0}],
     [{"name": "tests land (x)", "result": "pass", "verdict": "NO TESTS", "seconds": 2.0}]),
], ids=["groups", "timing", "queued", "ran", "skipped-no-failure-details", "no-tests"])
def test_integration_result(results, expected):
    row = {"M": "M", "wo": "w", "overlapping": [], "zones": ["A"]}
    assert integration_result(row, results, "now")["tests"] == expected


def test_recheck_result_records_compile_then_integration_groups():
    team = SimpleNamespace(m={}, dir=Path("fake"), c=lambda key, default=None: default)
    row = {"time": "then", "M": "M", "wo": "w", "overlapping": [], "zones": ["A"]}
    batches = [[{"name": "compile", "outcome": "PASS", "seconds": 1}],
               [{"name": "tests A", "outcome": "PASS", "seconds": 2}]]
    ports = queue_ports()
    ports.keep_recheck_logs = Mock()
    ports.now = lambda: 'now'
    ports.recheck_steps = lambda *_: ([('compile', 'c')], [('tests A', 't')])
    ports.git = Mock()
    ports.team_env = lambda *_: {}
    ports.step_results = stamped(batches)
    ports.no_check_judge = Mock()
    result = recheck_result(team, Path('tree'), row, ports=ports)
    assert result["tests"] == [{"name": "compile", "result": "pass", "seconds": 1, "group": "compile"},
                               {"name": "tests A", "result": "pass", "seconds": 2, "group": "integration"}]


def test_slow_tests_flag_ignores_group():
    rows = [{"step": "tests A (src)", "seconds": 1000, "queued": 50},
            {"name": "compile A", "seconds": 500}]
    expected = {"total_s": 950.0, "limit_s": 900,
                "steps": [{"step": "tests A (src)", "run_s": 950.0, "queued_s": 50}]}
    assert slow_tests_flag(rows) == expected
    assert slow_tests_flag([rows[0] | {"group": "integration"}, rows[1] | {"group": "compile"}]) == expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_steps, 'changed_tracked', 'compile_steps', 'made_stale', 'no_check_judge', 'reach', 'repo_test_steps', 'restore_build_changes', 'run_steps', 'team_env', 'zone_tests')
    isolate(monkeypatch, recheck_results, 'git', 'keep_recheck_logs', 'no_check_judge', 'now', 'recheck_steps', 'step_results', 'team_env')
