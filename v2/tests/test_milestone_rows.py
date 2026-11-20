import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_milestone_rows_absent_key():
    from codeteam2.deck.milestone_rows import milestone_rows

    assert milestone_rows({}, 30) == []


def test_milestone_rows_empty_list():
    from codeteam2.deck.milestone_rows import milestone_rows

    assert milestone_rows({"milestones": []}, 30) == []


@pytest.mark.parametrize(
    ("status", "glyph", "colour"),
    [
        ("completed", "✓", "green"),
        ("in_progress", "◐", "amber"),
        ("pending", "○", "dim"),
        ("?", "?", "amber"),
        ("unexpected", "?", "amber"),
    ],
)
def test_milestone_rows_status_glyph_and_colour(status, glyph, colour):
    from codeteam2.deck.milestone_rows import milestone_rows

    team = {"milestones": [{"id": "1", "subject": "Ship deck", "status": status}]}
    assert milestone_rows(team, 30)[1] == [(glyph + " ", colour), ("Ship deck", None)]


def test_milestone_rows_counts_completed_and_preserves_order():
    from codeteam2.deck.milestone_rows import milestone_rows

    team = {"milestones": [
        {"id": "3", "subject": "First", "status": "pending"},
        {"id": "1", "subject": "Second", "status": "completed"},
        {"id": "2", "subject": "Third", "status": "in_progress"},
    ]}
    assert milestone_rows(team, 30) == [
        [("milestones", "dim"), ("  1/3 done", "dim")],
        [("○ ", "dim"), ("First", None)],
        [("✓ ", "green"), ("Second", None)],
        [("◐ ", "amber"), ("Third", None)],
    ]


def test_milestone_rows_truncates_subject_to_width():
    from codeteam2.deck.milestone_rows import milestone_rows

    team = {"milestones": [{"id": "1", "subject": "Ship the deck panel", "status": "completed"}]}
    assert milestone_rows(team, 10)[1] == [("✓ ", "green"), ("Ship th…", None)]


def test_milestone_rows_does_not_truncate_subject_that_exactly_fits():
    from codeteam2.deck.milestone_rows import milestone_rows

    team = {"milestones": [{"id": "1", "subject": "Shipdeck", "status": "pending"}]}
    assert milestone_rows(team, 10)[1] == [("○ ", "dim"), ("Shipdeck", None)]
