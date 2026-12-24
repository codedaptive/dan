# codechi:test zut
import pytest

from dan.failures.pytest_duration import pytest_duration


@pytest.mark.parametrize("line,expected", [
    pytest.param("0.01s call pkg/test_a.py::t1", (0.01, "call", "pkg/test_a.py::t1"), id="call"),
    pytest.param("0.10s setup pkg/test_a.py::t1", (0.10, "setup", "pkg/test_a.py::t1"), id="setup"),
    pytest.param("0.02s teardown pkg/test_a.py::t1", (0.02, "teardown", "pkg/test_a.py::t1"), id="teardown"),
    pytest.param("0.20s call t.py::test_x[a::b]", (0.20, "call", "t.py::test_x[a::b]"), id="bracket-colons"),
    pytest.param("1.5s setup a", (1.5, "setup", "a"), id="no-colons"),
    pytest.param("   0.604s   call     pkg/test_b.py::t1  ",
                 (0.604, "call", "pkg/test_b.py::t1"), id="whitespace"),
    pytest.param("2s call a::t", (2.0, "call", "a::t"), id="integer"),
    pytest.param(".5s call a::t", None, id="missing-integer-part"),
    pytest.param("1.2.3s call a::t", None, id="multiple-decimals"),
    pytest.param("============ slowest durations ============", None, id="header"),
    pytest.param("1 skipped in 0.10s", None, id="summary"),
    pytest.param("0.01s pkg/test_a.py::t1", None, id="missing-phase"),
])
def test_pytest_duration(line, expected):
    assert pytest_duration(line) == expected
