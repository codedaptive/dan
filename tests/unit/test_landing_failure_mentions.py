# codechi:test zut
import pytest

from dan.landing.checks.g7_failure_lines import g7_failure_lines
from dan.landing.checks.held_failure import held_failure


@pytest.mark.parametrize("test,failure,expected", [
    pytest.param("pytest:tests/app/test_a.py::test_x", "tests/app/test_a.py:3 test_x", True, id="prefixed-id"),
    pytest.param("tests/app/test_a.py::test_x", "tests/app/test_a.py:3 test_x", True, id="bare-id"),
    pytest.param("pytest:tests/app/test_a.py::test_x", "pytest:tests/app/test_a.py::test_x: assert 1 == 2", True,
                 id="prefixed-failure"),
    pytest.param("tests/app/test_a.py::test_x", "tests/app/test_a.py:3 test_x_extra", False, id="extended-name"),
    pytest.param("tests/app/test_a.py::test_x", "tests/app/test_b.py:3 test_x", False, id="other-file"),
    pytest.param("", "tests/app/test_a.py:3 test_x == 2", False, id="empty-id"),
    pytest.param("tests/app/test_a.py::", "tests/app/test_a.py:3 test_x == 2", False, id="empty-last-part"),
    pytest.param("C:tests/app/test_a.py::test_x", "tests/app/test_a.py:3 test_x", False, id="relative-drive-prefix"),
])
def test_failure_mentions(test, failure, expected):
    from dan.landing.checks.failure_mentions import failure_mentions

    assert failure_mentions(test, failure) is expected


@pytest.mark.parametrize("lines,expected", [
    pytest.param([": boom"], False, id="empty-id-with-message"),
    pytest.param([""], False, id="empty-line"),
    pytest.param(["pytest:tests/app/test_a.py::test_x: assert 1 == 2"], True, id="prefixed-record"),
])
def test_held_failure(lines, expected):
    assert held_failure(lines, "tests/app/test_a.py:3 test_x == 2") is expected


@pytest.mark.parametrize("exit_code,tests,findings,expected", [
    pytest.param(0, [], ["linker: symbol table corrupt"], [], id="passing-proof"),
    pytest.param(1, [], ["first finding", "second finding"], ["first finding", "second finding"],
                 id="findings-only"),
    pytest.param(1, [{"test": "pytest:tests/app/test_a.py::test_x", "result_id": "result",
                      "outcome": "fail", "seconds": 0, "answered": False, "disputed": False,
                      "message": "assert 1 == 2"}], ["linker: x"],
                 ["pytest:tests/app/test_a.py::test_x: assert 1 == 2", "linker: x"], id="failure-and-finding"),
])
def test_g7_failure_lines(exit_code, tests, findings, expected):
    proof = {"exit": exit_code, "inventory": len(tests), "answered": 0, "ran": len(tests), "remaining": 0,
             "tests": tests, "refusal": None, "findings": findings, "feedback": []}
    assert g7_failure_lines(proof) == expected
