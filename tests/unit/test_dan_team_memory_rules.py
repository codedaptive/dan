# codechi:test zut
import pytest

from dan.model.decision import Decision
from dan.model.decision_rules import decision_rules


@pytest.mark.parametrize(
    ("recorded", "kwargs", "expected"),
    [
        pytest.param(
            [Decision("Plan", "2026-01-01", "A", "Old"),
             Decision("Plan", "2026-01-03", "B", "New")],
            {"replaced": True},
            [Decision("Plan", "2026-01-03", "B", "New"),
             Decision("Plan", "2026-01-01", "A", "Old", "2026-01-03")],
            id="replacement-date",
        ),
        pytest.param(
            [Decision("Plan", "2026-01-01", "A", "One"),
             Decision("Plan", "2026-01-02", "B", "Two"),
             Decision("Plan", "2026-01-03", "C", "Three")],
            {"replaced": True},
            [Decision("Plan", "2026-01-03", "C", "Three"),
             Decision("Plan", "2026-01-02", "B", "Two", "2026-01-03"),
             Decision("Plan", "2026-01-01", "A", "One", "2026-01-02")],
            id="replacement-chain",
        ),
        pytest.param(
            [Decision("Plan", "2026-01-01", "A", "Old", "2026-01-02"),
             Decision("Plan", "2026-01-03", "B", "New")],
            {"replaced": True},
            [Decision("Plan", "2026-01-03", "B", "New"),
             Decision("Plan", "2026-01-01", "A", "Old", "2026-01-02")],
            id="pre-replaced",
        ),
        pytest.param(
            [Decision("Release Plan", "2026-01-01", "A", "One"),
             Decision("Build Queue", "2026-01-02", "B", "Two")],
            {"words": "Release Build"}, [], id="every-word",
        ),
        pytest.param(
            [Decision("Release Plan", "2026-01-01", "A", "One"),
             Decision("Build Queue", "2026-01-02", "B", "Two")],
            {"words": "pLa ReLe"},
            [Decision("Release Plan", "2026-01-01", "A", "One")], id="casefold-substrings",
        ),
        pytest.param(
            [Decision("Plan", "2026-01-01", "A", "Old"),
             Decision("Plan", "2026-01-02", "B", "New")],
            {}, [Decision("Plan", "2026-01-02", "B", "New")], id="replaced-excluded-by-default",
        ),
        pytest.param(
            [Decision("First", "2026-01-02", "A", "One"),
             Decision("Second", "2026-01-03", "B", "Two"),
             Decision("Third", "2026-01-01", "C", "Three")],
            {}, [Decision("Second", "2026-01-03", "B", "Two"),
                 Decision("First", "2026-01-02", "A", "One"),
                 Decision("Third", "2026-01-01", "C", "Three")], id="date-order",
        ),
        pytest.param(
            [Decision("Plan", "2026-01-03", "A", "Old"),
             Decision("Plan", "2026-01-03", "B", "New")],
            {"replaced": True},
            [Decision("Plan", "2026-01-03", "B", "New"),
             Decision("Plan", "2026-01-03", "A", "Old", "2026-01-03")],
            id="same-subject-same-date-replacement",
        ),
    ],
)
def test_decision_rules(recorded, kwargs, expected):
    assert decision_rules(recorded, **kwargs) == expected
