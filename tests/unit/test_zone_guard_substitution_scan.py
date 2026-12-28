import sys

import pytest

from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.substitutions import substitutions


@pytest.mark.parametrize("command,expected,limit,steps,memo_limit", [
    pytest.param("$(($((echo hi) x)) x)", ["($((echo hi) x)) x"], 8, None, None, id="fallback-depth-2"),
    pytest.param("$((" * 40 + "echo hi" + ") x)" * 40,
                 ["(" + "$((" * 39 + "echo hi" + ") x)" * 39 + ") x"],
                 84, None, None, id="fallback-depth-40"),
    pytest.param("$((\\\n" * 40 + "echo hi" + ") x)" * 40,
                 ["(" + "$((" * 39 + "echo hi" + ") x)" * 39 + ") x"], 164, 1230, 1700, id="joined-depth-40"),
    pytest.param("$((\\\n" * 150 + "echo hi" + ") x)" * 150,
                 ["(" + "$((" * 149 + "echo hi" + ") x)" * 149 + ") x"], 604, 4530, 6400, id="joined-depth-150"),
])
def test_substitutions(command, expected, limit, steps, memo_limit, monkeypatch):
    original = SubstitutionScan.code
    calls = 0
    step_calls = 0
    memo_work = 0

    def count_memo_lines(code, line):
        nonlocal memo_work
        if not code.co_filename.endswith("words/span_memo.py"):
            return sys.monitoring.DISABLE
        memo_work += 1

    def count_memo_jumps(code, offset, destination):
        nonlocal memo_work
        if not code.co_filename.endswith("words/span_memo.py"):
            return sys.monitoring.DISABLE
        if destination < offset:
            memo_work += 1

    def counted_steps(original_step):
        def counted(*args, **kwargs):
            nonlocal step_calls
            step_calls += 1
            if steps is not None:
                assert step_calls <= steps
            return original_step(*args, **kwargs)
        return counted

    def counted(scan, nested):
        nonlocal calls
        calls += 1
        assert calls <= limit
        return original(scan, nested)

    monkeypatch.setattr(SubstitutionScan, "code", counted)
    monkeypatch.setattr(SubstitutionScan, "_step", counted_steps(SubstitutionScan._step))
    monkeypatch.setattr(SubstitutionScan, "expansion", counted_steps(SubstitutionScan.expansion))
    tool = sys.monitoring.PROFILER_ID
    sys.monitoring.use_tool_id(tool, "substitution memo lines")
    try:
        sys.monitoring.register_callback(tool, sys.monitoring.events.LINE, count_memo_lines)
        sys.monitoring.register_callback(tool, sys.monitoring.events.JUMP, count_memo_jumps)
        sys.monitoring.set_events(tool, sys.monitoring.events.LINE | sys.monitoring.events.JUMP)
        assert substitutions(command) == expected
    finally:
        sys.monitoring.set_events(tool, 0)
        sys.monitoring.register_callback(tool, sys.monitoring.events.LINE, None)
        sys.monitoring.register_callback(tool, sys.monitoring.events.JUMP, None)
        sys.monitoring.free_tool_id(tool)
    assert calls <= limit
    if steps is not None:
        assert step_calls <= steps
    if memo_limit is not None:
        assert memo_work <= memo_limit


@pytest.mark.parametrize("command", [
    pytest.param(r"echo \<<<E", id="escaped-here-string-refused"),
])
def test_substitutions_refused(command):
    with pytest.raises(ValueError, match="a here-doc the guard cannot place"):
        substitutions(command)
