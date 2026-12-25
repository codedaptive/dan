# codechi:test zut
import pytest

from dan.model.decision import Decision
from dan.model.team_memory_error import TeamMemoryError


@pytest.mark.parametrize(
    ("decision", "error"),
    [
        *[(Decision(f"Plan{char}next", "2026-01-01", "A", "Old"),
           "decision subject holds a line break")
          for char in ("\n", "\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", " ", " ")],
        (Decision("Plan | next", "2026-01-01", "A", "Old"), 'decision subject holds " | "'),
        (Decision("Plan |", "2026-01-01", "A", "Old"), 'decision subject holds " | "'),
        (Decision("Plan", "2026\n01", "A", "Old"), "decision date holds a line break"),
        (Decision("Plan", "2026 | 01", "A", "Old"), 'decision date holds " | "'),
        (Decision("Plan", "2026-01-01 |", "A", "Old"), 'decision date holds " | "'),
        (Decision("Plan", "2026-01-01", "A\nB", "Old"), "decision who holds a line break"),
        (Decision("Plan", "2026-01-01", "A | B", "Old"), 'decision who holds " | "'),
        (Decision("Plan", "2026-01-01", "A |", "Old"), 'decision who holds " | "'),
        (Decision("Plan", "2026-01-01", "A", "Old\nnew"), "decision text holds a line break"),
        (Decision("Plan", "2026-01-01", "A", "Old", "2026\n01"), "decision replaced holds a line break"),
        (Decision("Plan | x\ny", "2026-01-01", "A", "Old"), "decision subject holds a line break"),
        (Decision("Plan | x", "2026\n01", "A", "Old"), 'decision subject holds " | "'),
        (Decision("Plan", "2026 | x\ny", "A", "Old"), "decision date holds a line break"),
        (Decision("Plan", "2026 | x", "A\nB", "Old"), 'decision date holds " | "'),
        (Decision("Plan", "2026-01-01", "A | B\nC", "Old"), "decision who holds a line break"),
        (Decision("Plan", "2026-01-01", "A | B", "Old\nnew"), 'decision who holds " | "'),
        (Decision("Plan", "2026-01-01", "A", "Old\nnew", "2026\n01"), "decision text holds a line break"),
        (Decision("Plan", "2026-01-01", "A", "Old | with detail"), None),
        (Decision("Plan|", "2026-01-01", "A", "Old"), None),
        (Decision("Plan", "2026-01-01", "|", "Old"), None),
        (Decision("Plan", "2026-01-01", "A", "Old |"), None),
        (Decision("", "2026-01-01", "A", "Old"), None),
        (Decision("Plan", "2026-01-01", "A", "Old", "2026-01-03"), None),
        (Decision("Plan", "2026-01-01", "A", "Old", "2026 | 01"), None),
    ],
)
def test_decision_check(decision: Decision, error: str | None) -> None:
    if error is None:
        assert decision.check() is None
    else:
        with pytest.raises(TeamMemoryError) as caught:
            decision.check()
        assert str(caught.value) == error
