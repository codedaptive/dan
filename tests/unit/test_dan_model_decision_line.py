# codechi:test zut
import pytest

from dan.model.decision import Decision
from dan.model.decision_line import DecisionLine
from dan.model.team_memory_error import TeamMemoryError


@pytest.mark.parametrize(
    ("line", "replaced", "record"),
    [
        ("- Release Plan | 2026-01-01 | A | Old", False,
         Decision("Release Plan", "2026-01-01", "A", "Old")),
        ("- Release Plan | 2026-01-01 | A | Old | replaced 2026-01-03", True,
         Decision("Release Plan", "2026-01-01", "A", "Old", "2026-01-03")),
        ("- Release Plan | 2026-01-01 | A | Old | with detail", False,
         Decision("Release Plan", "2026-01-01", "A", "Old | with detail")),
        ("- Release Plan | 2026-01-01 | A", False, None),
        ("- Release Plan | 2026-01-01 | A | Old", True, None),
    ],
)
def test_decision_line(line, replaced, record):
    if record is None:
        with pytest.raises(TeamMemoryError):
            DecisionLine.parse(line, replaced)
    else:
        assert DecisionLine.format(record) == line
        assert DecisionLine.parse(line, replaced) == record
