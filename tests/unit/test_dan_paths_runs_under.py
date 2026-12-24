# codechi:test zut
import pytest

from dan.paths.runs_under import runs_under


CHAIN = {300: (200, 0.0), 200: (100, 0.0), 100: (1, 0.0)}


@pytest.mark.parametrize("table, pid, ancestor, expected, guard", [
    pytest.param(CHAIN, 300, 100, True, False, id="multi-hop-chain"),
    pytest.param({300: (250, 0.0), 100: (1, 0.0)}, 300, 100, False, False, id="absent-parent"),
    pytest.param({}, 100, 100, True, False, id="pid-is-ancestor-empty-table"),
    pytest.param({}, 300, 100, False, False, id="empty-table-pid-not-ancestor"),
    pytest.param(CHAIN, 300, "100", False, True, id="ancestor-string"),
    pytest.param(CHAIN, 300, 100.0, False, True, id="ancestor-float"),
    pytest.param(CHAIN, 300, True, False, True, id="ancestor-bool"),
    pytest.param(CHAIN, 300, 0, False, True, id="ancestor-zero"),
    pytest.param(CHAIN, 300, -1, False, True, id="ancestor-negative"),
    pytest.param({300: (200, 0.0), 200: (300, 0.0)}, 300, 100, False, False, id="parent-loop"),
])
def test_runs_under(table, pid, ancestor, expected, guard):
    def read_table():
        if guard:
            pytest.fail("invalid ancestor must not read the process table")
        return table

    assert runs_under(read_table, pid, ancestor) is expected
