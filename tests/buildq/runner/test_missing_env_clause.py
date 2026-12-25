# codechi:test zut
from copy import deepcopy

import pytest

from dan.buildq.runner.missing_env_clause import missing_env_clause


@pytest.mark.parametrize("state,fields,current_fields,expected,calls", [
    pytest.param(
        "broken", {"reason": "process gone", "env_missing": ["ZZ_PASSWORD", "AA_TOKEN"]}, {},
        {"reason": "process gone; missing env: AA_TOKEN, ZZ_PASSWORD", "env_missing": ["ZZ_PASSWORD", "AA_TOKEN"]},
        0, id="broken-with-reason",
    ),
    pytest.param(
        "done", {"result": "FAIL", "env_missing": ["AA_TOKEN"]}, {},
        {"result": "FAIL", "env_missing": ["AA_TOKEN"], "reason": "missing env: AA_TOKEN"},
        0, id="fail-result",
    ),
    pytest.param(
        "done", {"exit": 2, "env_missing": ["AA_TOKEN"]}, {},
        {"exit": 2, "env_missing": ["AA_TOKEN"], "reason": "missing env: AA_TOKEN"},
        0, id="nonzero-exit",
    ),
    pytest.param(
        "done", {"exit": "unknown", "env_missing": ["AA_TOKEN"]}, {},
        {"exit": "unknown", "env_missing": ["AA_TOKEN"]}, 0, id="unknown-exit",
    ),
    pytest.param(
        "done", {"exit": 0, "env_missing": ["AA_TOKEN"]}, {},
        {"exit": 0, "env_missing": ["AA_TOKEN"]}, 0, id="zero-exit",
    ),
    pytest.param(
        "done", {"result": "PASS", "exit": 0, "env_missing": ["AA_TOKEN"]}, {},
        {"result": "PASS", "exit": 0, "env_missing": ["AA_TOKEN"]}, 0, id="pass",
    ),
    pytest.param("broken", {"env_missing": []}, {}, {"env_missing": []}, 0, id="empty-missing"),
    pytest.param("broken", {"env_missing": None}, {}, {"env_missing": None}, 0, id="none-missing"),
    pytest.param(
        "broken", {}, {"env_missing": ["AA_TOKEN"]}, {"reason": "missing env: AA_TOKEN"},
        1, id="from-current",
    ),
    pytest.param(
        "broken", {"env_missing": []}, {"env_missing": ["AA_TOKEN"]},
        {"env_missing": []}, 0, id="fields-over-current",
    ),
    pytest.param(
        "done", {}, {"env_missing": ["AA_TOKEN"]}, {}, 0, id="lazy-not-failed",
    ),
    pytest.param(
        "broken", {"env_missing": ["AA_TOKEN"]}, {"env_missing": ["OTHER_KEY"]},
        {"env_missing": ["AA_TOKEN"], "reason": "missing env: AA_TOKEN"}, 0, id="lazy-fields-present",
    ),
])
def test_missing_env_clause(state, fields, current_fields, expected, calls):
    original = deepcopy(fields)
    reads = []

    def current():
        reads.append(True)
        return current_fields

    result = missing_env_clause(state, fields, current)

    assert result == expected
    assert result is not fields
    assert fields == original
    assert len(reads) == calls
