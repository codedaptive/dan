# codechi:test zut
import pytest

from dan.review.attribution import refusal_cause


@pytest.mark.parametrize("step, expected", [
    pytest.param(
        {"outcome": "FAIL", "tail": ["tool-check: REFUSED: the check could not run: cctao is not on PATH nor in /home/fixture/.local/bin   "]},
        "the check could not run: cctao is not on PATH nor in /home/fixture/.local/bin", id="prefixed-cause"),
    pytest.param({"outcome": "FAIL"}, None, id="no-tail"),
    pytest.param({"outcome": "FAIL", "tail": ["FAILED test_example"]}, None, id="no-marker"),
    pytest.param(
        {"outcome": "FAIL", "tail": [
            "tool-check: REFUSED: the check could not run: earlier cause",
            "tool-check: REFUSED: the check could not run: later cause  ",
            "end of log"]},
        "the check could not run: later cause", id="last-marker"),
    pytest.param(
        {"outcome": "PASS", "tail": ["tool-check: REFUSED: the check could not run: stale"]},
        None, id="queue-pass"),
    pytest.param(
        {"result": "pass", "tail": ["tool-check: REFUSED: the check could not run: stale"]},
        None, id="recheck-pass"),
    pytest.param(
        {"result": "fail", "tail": ["tool-check: REFUSED: the check could not run: git failed"]},
        "the check could not run: git failed", id="recheck-fail"),
])
def test_refusal_cause(step, expected):
    assert refusal_cause(step) == expected
