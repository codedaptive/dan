import pytest

from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.substitutions import substitutions


@pytest.mark.parametrize("command,expected,limit", [
    pytest.param("$(($((echo hi) x)) x)", ["($((echo hi) x)) x"], 8, id="fallback-depth-2"),
    pytest.param("$((" * 40 + "echo hi" + ") x)" * 40,
                 ["(" + "$((" * 39 + "echo hi" + ") x)" * 39 + ") x"],
                 84, id="fallback-depth-40"),
])
def test_substitutions(command, expected, limit, monkeypatch):
    original = SubstitutionScan.code
    calls = 0

    def counted(scan, nested):
        nonlocal calls
        calls += 1
        assert calls <= limit
        return original(scan, nested)

    monkeypatch.setattr(SubstitutionScan, "code", counted)
    assert substitutions(command) == expected
    assert calls <= limit
