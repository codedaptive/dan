import pytest

from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.substitutions import substitutions


@pytest.mark.parametrize("command,expected,limit,steps", [
    pytest.param("$(($((echo hi) x)) x)", ["($((echo hi) x)) x"], 8, None, id="fallback-depth-2"),
    pytest.param("$((" * 40 + "echo hi" + ") x)" * 40,
                 ["(" + "$((" * 39 + "echo hi" + ") x)" * 39 + ") x"],
                 84, None, id="fallback-depth-40"),
    pytest.param("$((\\\n" * 40 + "echo hi" + ") x)" * 40,
                 ["(" + "$((" * 39 + "echo hi" + ") x)" * 39 + ") x"], 164, 1230, id="joined-depth-40"),
    pytest.param("$((\\\n" * 150 + "echo hi" + ") x)" * 150,
                 ["(" + "$((" * 149 + "echo hi" + ") x)" * 149 + ") x"], 604, 4530, id="joined-depth-150"),
])
def test_substitutions(command, expected, limit, steps, monkeypatch):
    original = SubstitutionScan.code
    calls = 0
    step_calls = 0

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
    assert substitutions(command) == expected
    assert calls <= limit
    if steps is not None:
        assert step_calls <= steps


@pytest.mark.parametrize("command", [
    pytest.param(r"echo \<<<E", id="escaped-here-string-refused"),
])
def test_substitutions_refused(command):
    with pytest.raises(ValueError, match="a here-doc the guard cannot place"):
        substitutions(command)
