# codechi:test rit
import pytest


from dan.deck.render.milestones_panel_rows import milestones_panel_rows


def task(status, subject="Ship deck", task_id="1"):
    return {"id": task_id, "subject": subject, "status": status}


def one_team(*tasks, name="alpha"):
    return [{"name": name, "milestones": list(tasks)}]


# (case, teams, width, which rows: None for all or the index of one, the rows or row)
CASES = [
    ("no teams", [], 30, None, []),
    ("no key, an empty list or None", [{"name": "alpha"}, {"name": "beta", "milestones": []},
                                       {"name": "gamma", "milestones": None}], 30, None, []),
    ("two teams in the given order, each a header then its tasks",
     [{"name": "beta", "milestones": [task("pending", "First", "3"), task("completed", "Second", "1"),
                                      task("in_progress", "Third", "2")]},
      {"name": "skip"},
      {"name": "alpha", "milestones": [task("completed", "Only")]}], 30, None,
     [[("beta", "bold"), ("  1/3 done", "dim")],
      [("○ ", "dim"), ("First", None)],
      [("✓ ", "green"), ("Second", None)],
      [("◐ ", "amber"), ("Third", None)],
      [("alpha", "bold"), ("  1/1 done", "dim")],
      [("✓ ", "green"), ("Only", None)]]),
    ("a team without a name", [{"milestones": [task("pending", "Ship")]}], 30, 0,
     [("?", "bold"), ("  0/1 done", "dim")]),
    ("done counts only completed tasks",
     one_team(*(task(status, subject, str(n)) for n, (status, subject) in enumerate(
         (("completed", "a"), ("in_progress", "b"), ("pending", "c"), ("deleted", "d"), ("completed", "e")), 1))),
     30, 0, [("alpha", "bold"), ("  2/5 done", "dim")]),
    *((f"glyph for {status}", one_team(task(status)), 30, 1, [mark, ("Ship deck", None)])
      for status, mark in (("completed", ("✓ ", "green")), ("in_progress", ("◐ ", "amber")),
                           ("pending", ("○ ", "dim")), ("?", ("? ", "amber")), ("unexpected", ("? ", "amber")))),
    ("a subject cut to the width with a closing ellipsis", one_team(task("completed", "Ship the deck panel")), 10, 1,
     [("✓ ", "green"), ("Ship th…", None)]),
    ("a subject that exactly fits", one_team(task("pending", "Shipdeck")), 10, 1, [("○ ", "dim"), ("Shipdeck", None)]),
    ("lists with milestones", [{"name": "alpha", "milestones": [task("completed", "First"), task("pending", "Second")],
                                "task_lists": {"summary": ["M1 open 1", "M2 open 2"],
                                               "exceptions": ["late one", "late two"]}}], 30, None,
     [[("alpha", "bold"), ("  1/2 done", "dim")], [("✓ ", "green"), ("First", None)],
      [("○ ", "dim"), ("Second", None)], [("M1 open 1", "dim")], [("M2 open 2", "dim")],
      [("late one", "amber")], [("late two", "amber")]]),
    ("lists without milestones", [{"name": "alpha", "task_lists": {"summary": ["M1 open 1"],
                                                                      "exceptions": ["late one"]}}], 30, None,
     [[("alpha", "bold")], [("M1 open 1", "dim")], [("late one", "amber")]]),
    ("unavailable lists without milestones", [{"name": "alpha", "task_lists": "?"}], 30, None,
     [[("alpha", "bold"), ("  lists ?", "amber")]]),
    ("unavailable lists with milestones", [{"name": "alpha", "milestones": [task("pending", "First")],
                                            "task_lists": "?"}], 30, None,
     [[("alpha", "bold"), ("  0/1 done", "dim"), ("  lists ?", "amber")], [("○ ", "dim"), ("First", None)]]),
    ("exception cut to width", [{"name": "alpha", "task_lists": {"summary": [], "exceptions": ["12345678901"]}}],
     10, None, [[("alpha", "bold")], [("123456789…", "amber")]]),
    ("exception exactly fits", [{"name": "alpha", "task_lists": {"summary": [], "exceptions": ["1234567890"]}}],
     10, None, [[("alpha", "bold")], [("1234567890", "amber")]]),
]


@pytest.mark.parametrize(("teams", "width", "index", "expected"), [case[1:] for case in CASES],
                         ids=[case[0] for case in CASES])
def test_milestones_panel_rows(teams, width, index, expected):
    rows = milestones_panel_rows(teams, width)
    assert (rows if index is None else rows[index]) == expected
