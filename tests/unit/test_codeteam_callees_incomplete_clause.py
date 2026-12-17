# codechi:test zut
import pytest

from dan.failures.integration import callees_incomplete_clause


@pytest.mark.parametrize("result", [{}, {"callees_incomplete": []}])
def test_missing_or_empty_callees_incomplete_has_no_clause(result):
    assert callees_incomplete_clause(result) == ""
