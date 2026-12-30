# codechi:test zut
from pathlib import Path

import pytest

from dan.model.handoff_path import OLD_HANDOFF_PATH, handoff_path
from dan.model.team_memory_error import TeamMemoryError


@pytest.mark.parametrize("ledger, seat, expected", [
    (Path("/t/ledger"), "orc", Path("/t/ledger/handoffs/orc.md")),
    (Path("/t/ledger"), "port-coder-1", Path("/t/ledger/handoffs/port-coder-1.md")),
])
def test_handoff_path(ledger, seat, expected):
    assert handoff_path(ledger, seat) == expected


@pytest.mark.parametrize("seat", ["a/b", "", ".", ".."])
def test_handoff_path_refused(seat):
    with pytest.raises(TeamMemoryError):
        handoff_path(Path("/t/ledger"), seat)


def test_old_handoff_path():
    assert OLD_HANDOFF_PATH == Path("ledger/reports/handoff.md")
