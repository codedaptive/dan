# codechi:test rit
import pytest

from dan.lists.exceptions import exceptions
from dan.lists.summary import summary


# Each task row is id, subject, status, age in hours, blocked ids, description.
NOW = 1_000_000


@pytest.mark.parametrize("lists,stale_h,milestone_h,expected", [
    pytest.param({"acme-loop": [("1", "map", "in_progress", 5, [], "")]}, 4, 4,
                 [("acme-loop#1", "in progress", "unchanged", "4 h", "map")], id="stale"),
    pytest.param({"acme-loop": [("1", "map", "in_progress", 3, [], "")]}, 4, 4,
                 [], id="fresh"),
    pytest.param({"acme-loop": [("1", "map", "in_progress", 3, [], "")]}, 2.5, 4,
                 [("acme-loop#1", "2.5 h", "map")], id="fractional-stale-threshold"),
    pytest.param({"acme-loop": [("1", "map", "in_progress", 4, [], "")]}, 4, 4,
                 [], id="stale-boundary"),
    pytest.param({"acme-loop": [("1", "map", "pending", 0, ["2"], ""),
                                ("2", "other", "pending", 0, [], "")]}, 4, 4,
                 [("acme-loop#1", "#2", "pending", "map")], id="blocked-pending"),
    pytest.param({"acme-loop": [("1", "map", "pending", 0, ["2"], ""),
                                ("2", "other", "in_progress", 0, [], "")]}, 4, 4,
                 [("acme-loop#1", "#2", "in_progress", "map")], id="blocked-in-progress"),
    pytest.param({"acme-loop": [("1", "map", "pending", 0, ["2"], "")],
                  "acme-other": [("2", "other", "completed", 0, [], "")]}, 4, 4,
                 [("acme-loop#1", "#2", "missing", "map")], id="blocked-missing-in-same-list"),
    pytest.param({"acme-loop": [("1", "map", "pending", 0, ["2"], ""),
                                ("2", "other", "completed", 0, [], "")]}, 4, 4,
                 [], id="blocked-completed"),
    pytest.param({"acme-loop": [("1", "ask Bob", "pending", 0, [], "")]}, 4, 4,
                 [("acme-loop#1", "waits on Bob")], id="waits-on-bob"),
    pytest.param({"acme-loop": [("1", "ask Bob", "completed", 0, [], "")]}, 4, 4,
                 [], id="bob-completed"),
    pytest.param({"acme-loop": [("1", "ask Bobby", "pending", 0, [], "")]}, 4, 4,
                 [], id="bob-is-a-word"),
    pytest.param({"acme-milestones": [("1", "M9: milestone", "completed", 0, [], "")],
                  "acme-loop": [("2", "[M9] map", "pending", 0, [], "")]}, 4, 4,
                 [("M9", "done in acme-milestones", "open in acme-loop#2")], id="milestone-done-lane-open"),
    pytest.param({"acme-milestones": [("1", "[M9] milestone", "pending", 0, [], "")],
                  "acme-z": [("2", "M9 G9 map", "completed", 0, [], "")],
                  "acme-a": [("3", "M9: build", "completed", 0, [], "")]}, 4, 4,
                 [("M9", "open in acme-milestones", "done in acme-a, acme-z")], id="milestone-open-lanes-done-sorted"),
    pytest.param({"acme-milestones": [("1", "M9: milestone", "pending", 0, [], "")]}, 4, 4,
                 [], id="pending-milestone-without-lanes"),
    pytest.param({"acme-milestones": [("1", "M9: milestone", "in_progress", 0, [], "")]}, 4, 4,
                 [("M9", "no open task")], id="current-without-open-lane-task"),
    pytest.param({"acme-milestones": [("1", "M9: milestone", "in_progress", 3, [], "")],
                  "acme-loop": [("2", "M9 map", "pending", 3, [], "")]}, 4, 2.5,
                 [("M9", "changed", "2.5 h")], id="current-no-recent-task"),
    pytest.param({"acme-milestones": [("1", "M9: milestone", "in_progress", 3, [], "")],
                  "acme-loop": [("2", "M9 map", "pending", 1, [], "")]}, 4, 2.5,
                 [], id="current-recent-lane-task"),
    pytest.param({"acme-milestones": [("1", "M9: milestone", "pending", 3, [], "")],
                  "acme-loop": [("2", "M9 map", "pending", 3, [], "")]}, 4, 2.5,
                 [], id="pending-milestone-not-current"),
    pytest.param({"acme-loop": [("1", "cite S-215", "completed", 0, [], "")]}, 4, 4,
                 [("acme-loop#1", "S-215")], id="cites-subject"),
    pytest.param({"acme-loop": [("1", "map", "pending", 0, [], "see D-12")]}, 4, 4,
                 [("acme-loop#1", "D-12", "map")], id="cites-description"),
    pytest.param({"acme-loop": [("1", 'Bob: "yes"', "completed", 0, [], "")]}, 4, 4,
                 [("acme-loop#1", "quotes Bob")], id="quote-subject"),
    pytest.param({"acme-loop": [("1", "map", "completed", 0, [], 'Bob: "yes"')]}, 4, 4,
                 [("acme-loop#1", "quotes Bob", "map")], id="quote-colon"),
    pytest.param({"acme-loop": [("1", "map", "completed", 0, [], 'Bob "make it so"')]}, 4, 4,
                 [("acme-loop#1", "quotes Bob", "map")], id="quote-mark"),
    pytest.param({"acme-loop": [("1", "map", "completed", 0, [], "Bob, 2026-11-18: no")]}, 4, 4,
                 [("acme-loop#1", "quotes Bob", "map")], id="quote-dated"),
    pytest.param({"acme-loop": [("1", "R-43", "completed", 0, [], 'Bob: "yes"')]}, 4, 4,
                 [("acme-loop#1", "cites", "R-43")], id="citation-before-quote-once"),
    pytest.param({"acme-milestones": [("1", "M2: map", "completed", 1, [], "")],
                  "acme-loop": [("2", "[M2] map", "completed", 1, [], ""),
                                ("3", "other", "in_progress", 1, ["2"], "")]}, 4, 4,
                 [], id="nothing-to-report"),
])
def test_exceptions(lists, stale_h, milestone_h, expected):
    tasks = {name: [dict(id=i, subject=subject, status=status, mtime=NOW - age * 3600,
                         blockedBy=blocked, description=description)
                    for i, subject, status, age, blocked, description in rows]
             for name, rows in lists.items()}
    lines = exceptions(tasks, "acme-milestones", NOW, stale_h, milestone_h)
    assert len(lines) == len(expected)
    for tokens in expected:
        assert sum(line.startswith("LISTS: ") and all(token in line for token in tokens)
                   for line in lines) == 1


@pytest.mark.parametrize("lists,expected", [
    pytest.param({"acme-milestones": [("1", "M10: release", "pending", 0, [], ""),
                                      ("2", "M2: map", "completed", 1, [], "")],
                  "acme-loop": [("3", "[M2] plan", "pending", 0, [], ""),
                                ("4", "M2 G9 build", "in_progress", 5, [], ""),
                                ("5", "M2: test", "in_progress", 1, [], ""),
                                ("6", "fix M2 later", "completed", 0, [], "")]},
                 ["M2: 1 open, 2 in progress, 1 done, 1 stalled",
                  "M10: 1 open, 0 in progress, 0 done, 0 stalled"], id="counts-and-numeric-order"),
    pytest.param({"acme-loop": [("1", "M9: map", "in_progress", 4, [], "")]},
                 ["M9: 0 open, 1 in progress, 0 done, 0 stalled"], id="stalled-boundary"),
    pytest.param({"acme-loop": [("1", "fix M9 later", "pending", 0, [], "")]},
                 [], id="no-leading-tag"),
    pytest.param({}, [], id="empty"),
])
def test_summary(lists, expected):
    tasks = {name: [dict(id=i, subject=subject, status=status, mtime=NOW - age * 3600,
                         blockedBy=blocked, description=description)
                    for i, subject, status, age, blocked, description in rows]
             for name, rows in lists.items()}
    assert summary(tasks, NOW, 4) == expected
