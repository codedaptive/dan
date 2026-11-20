import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from codeteam2.deck.milestones_panel_rows import milestones_panel_rows


def test_no_teams_gives_no_rows():
    assert milestones_panel_rows([], 30) == []


def test_teams_without_the_key_or_with_empty_lists_give_no_rows():
    teams = [{"name": "alpha"}, {"name": "beta", "milestones": []}, {"name": "gamma", "milestones": None}]
    assert milestones_panel_rows(teams, 30) == []


def test_two_teams_in_given_order_each_get_a_header_then_their_tasks():
    teams = [
        {"name": "beta", "milestones": [
            {"id": "3", "subject": "First", "status": "pending"},
            {"id": "1", "subject": "Second", "status": "completed"},
            {"id": "2", "subject": "Third", "status": "in_progress"},
        ]},
        {"name": "skip"},
        {"name": "alpha", "milestones": [{"id": "1", "subject": "Only", "status": "completed"}]},
    ]
    assert milestones_panel_rows(teams, 30) == [
        [("beta", "bold"), ("  1/3 done", "dim")],
        [("○ ", "dim"), ("First", None)],
        [("✓ ", "green"), ("Second", None)],
        [("◐ ", "amber"), ("Third", None)],
        [("alpha", "bold"), ("  1/1 done", "dim")],
        [("✓ ", "green"), ("Only", None)],
    ]


def test_a_team_without_a_name_shows_a_question_mark():
    teams = [{"milestones": [{"id": "1", "subject": "Ship", "status": "pending"}]}]
    assert milestones_panel_rows(teams, 30)[0] == [("?", "bold"), ("  0/1 done", "dim")]


def test_done_counts_only_completed_tasks():
    teams = [{"name": "alpha", "milestones": [
        {"id": "1", "subject": "a", "status": "completed"},
        {"id": "2", "subject": "b", "status": "in_progress"},
        {"id": "3", "subject": "c", "status": "pending"},
        {"id": "4", "subject": "d", "status": "deleted"},
        {"id": "5", "subject": "e", "status": "completed"},
    ]}]
    assert milestones_panel_rows(teams, 30)[0] == [("alpha", "bold"), ("  2/5 done", "dim")]


@pytest.mark.parametrize(
    ("status", "mark"),
    [
        ("completed", ("✓ ", "green")),
        ("in_progress", ("◐ ", "amber")),
        ("pending", ("○ ", "dim")),
        ("?", ("? ", "amber")),
        ("unexpected", ("? ", "amber")),
    ],
)
def test_glyph_and_colour_per_status(status, mark):
    teams = [{"name": "alpha", "milestones": [{"id": "1", "subject": "Ship deck", "status": status}]}]
    assert milestones_panel_rows(teams, 30)[1] == [mark, ("Ship deck", None)]


def test_subject_is_cut_to_width_with_a_closing_ellipsis():
    teams = [{"name": "alpha", "milestones": [{"id": "1", "subject": "Ship the deck panel", "status": "completed"}]}]
    assert milestones_panel_rows(teams, 10)[1] == [("✓ ", "green"), ("Ship th…", None)]


def test_subject_that_exactly_fits_is_not_cut():
    teams = [{"name": "alpha", "milestones": [{"id": "1", "subject": "Shipdeck", "status": "pending"}]}]
    assert milestones_panel_rows(teams, 10)[1] == [("○ ", "dim"), ("Shipdeck", None)]
