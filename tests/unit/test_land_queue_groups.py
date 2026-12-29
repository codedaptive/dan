# codechi:test zit
"""Step rows identify their batch without changing other fields."""

import pytest
from dan.landing.queue.timing import slow_tests_flag, stage2_record


QUEUED = [{"name": "zone", "outcome": "PASS", "seconds": 614.04, "queued": 612},
          {"name": "v2", "outcome": "PASS", "seconds": 3.0}]
RAN = [{"name": "job", "outcome": "PASS", "seconds": 20.0, "queued": 12, "ran": 7},
       {"name": "cached", "outcome": "PASS", "seconds": 3.0, "ran": 0},
       {"name": "plain", "outcome": "PASS", "seconds": 2.0}]


@pytest.mark.parametrize("results,kwargs,expected", [
    ([{"name": "one", "outcome": "PASS", "seconds": 1.24, "queued": 2},
      {"name": "two", "outcome": "FAIL", "seconds": 3.16, "stopped_by": "disk"}], {"group": group},
     [{"step": "one", "result": "pass", "seconds": 1.24, "queued": 2, "group": group},
      {"step": "two", "result": "disk", "seconds": 3.16, "group": group}])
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
    (QUEUED, {}, [{"step": "zone", "result": "pass", "seconds": 614.04, "queued": 612},
                  {"step": "v2", "result": "pass", "seconds": 3.0}]),
    (RAN, {}, [{"step": "job", "result": "pass", "seconds": 20.0, "queued": 12, "ran": 7},
               {"step": "cached", "result": "pass", "seconds": 3.0, "ran": 0},
               {"step": "plain", "result": "pass", "seconds": 2.0}]),
    ([{"name": "compile A", "outcome": "PASS", "seconds": 1.24, "tail": ["noise"]},
      {"name": "tests A", "outcome": "HUNG", "seconds": 2.36, "tail": []}], {},
     [{"step": "compile A", "result": "pass", "seconds": 1.24}, {"step": "tests A", "result": "hung", "seconds": 2.36}]),
    ([{"name": "tests land (x)", "outcome": "PASS", "verdict": "NO TESTS", "seconds": 2.0}], {},
     [{"step": "tests land (x)", "result": "pass", "verdict": "NO TESTS", "seconds": 2.0}]),
], ids=["unit", "compile", "timing-records", "zero-timestamps", "queued", "ran", "hung-no-tail", "no-tests"])
def test_stage2_record(results, kwargs, expected):
    assert stage2_record(results, **kwargs) == expected


def test_slow_tests_flag_ignores_group():
    rows = [{"step": "tests A (src)", "seconds": 1000, "queued": 50},
            {"name": "compile A", "seconds": 500}]
    expected = {"total_s": 950.0, "limit_s": 900,
                "steps": [{"step": "tests A (src)", "run_s": 950.0, "queued_s": 50}]}
    assert slow_tests_flag(rows) == expected
    assert slow_tests_flag([rows[0] | {"group": "integration"}, rows[1] | {"group": "compile"}]) == expected
