import pytest

from codeteam_refusal_cause import BATCH, COULD_NOT_RUN, batch_name, refusal_cause


@pytest.mark.parametrize("step, expected", [
    pytest.param(
        {"outcome": "FAIL", "tail": ["tool-check: REFUSED: the check could not run: tm is not on PATH   "]},
        "the check could not run: tm is not on PATH", id="prefixed-cause"),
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
    assert COULD_NOT_RUN == "the check could not run:"
    assert refusal_cause(step) == expected


@pytest.mark.parametrize("cause, expected", [
    pytest.param("the check could not run: tm is not on PATH",
                 "compile batch (the check could not run: tm is not on PATH)", id="tm-missing"),
])
def test_batch_name(cause, expected):
    assert BATCH == "compile batch ("
    assert batch_name(cause) == expected
