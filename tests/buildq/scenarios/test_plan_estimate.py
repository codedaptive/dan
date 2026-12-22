# codechi:test zut
import pytest

from dan.buildq.slot.parse_estimate import parse_estimate
from dan.buildq.slot.plan_estimate import plan_estimate
from dan.model.process import Result


@pytest.mark.parametrize("text, expected", [
    pytest.param(
        "size: this proof would run 3 tests, about 45 s by their stored durations.",
        0.75, id="seconds",
    ),
    pytest.param(
        "size: this proof would run 40 tests, about 12.5 min by their stored durations.",
        12.5, id="minutes",
    ),
    pytest.param(
        "size: this proof counts 9 tests: 6 answered (by stored results, receipts, or left alone), "
        "and 3 tests to run, about 2.0 min by their stored durations.",
        2.0, id="answered-and-run",
    ),
    pytest.param(
        "header\nsize: this proof would run 3 tests, about 45 s by their stored durations.\ntrailer",
        0.75, id="among-lines",
    ),
    pytest.param(
        "size: this proof would run 5 tests, about 1.5 min by the stored durations of 3 of them; "
        "how long the other 2 take is not yet known.",
        None, id="partial-history",
    ),
    pytest.param(
        "size: this proof would run 5 tests, how long they take is not yet known: none has a stored duration.",
        None, id="no-history",
    ),
    pytest.param(
        "size: how many tests this proof would run is not yet known: no current stored listing covers "
        "the tests of 2 files or nodes (a, b), as --plan lists and builds nothing; the listings name "
        "4 tests more, about 3.0 min by their stored durations.",
        None, id="unknown-listing",
    ),
    pytest.param("", None, id="empty"),
])
def test_parse_estimate(text, expected):
    assert parse_estimate(text) == expected


@pytest.mark.parametrize("args, argv, code, duration, expected", [
    pytest.param(
        ["prove", "--level", "zut", "--base", "abc"],
        ["ccjin", "prove", "--level", "zut", "--base", "abc", "--plan"],
        0, 0, 12.5, id="plan-appended",
    ),
    pytest.param(
        ["prove", "--level", "zut", "--", "-k", "example"],
        ["ccjin", "prove", "--level", "zut", "--plan", "--", "-k", "example"],
        0, 0, 12.5, id="plan-before-separator",
    ),
    pytest.param(
        ["prove", "--json", "--level", "zut"],
        ["ccjin", "prove", "--level", "zut", "--plan"], 0, 0, 12.5, id="drop-json",
    ),
    pytest.param(
        ["prove", "--json=1", "--", "--json"],
        ["ccjin", "prove", "--plan", "--", "--json"], 0, 0, 12.5, id="drop-json-value-before-separator",
    ),
    pytest.param(
        ["prove"], ["ccjin", "prove", "--plan"], 1, 0, None, id="nonzero-exit",
    ),
    pytest.param(
        ["prove"], ["ccjin", "prove", "--plan"], 0, 31, None, id="timeout",
    ),
])
def test_plan_estimate(ports, args, argv, code, duration, expected):
    ports.env["TEST_PLAN_ENV"] = "present"
    ports.proc.programs["ccjin"] = lambda call: (
        duration,
        Result(code, b"size: this proof would run 40 tests, about 12.5 min by their stored durations."),
    )
    assert plan_estimate(ports, "ccjin", args) == expected
    process, = ports.proc.processes.values()
    assert list(process.invocation.argv) == argv
    assert process.invocation.cwd == str(ports.cwd)
    assert process.invocation.env == dict(ports.env)
