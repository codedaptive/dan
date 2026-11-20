import copy

from test_deck import find_box, render_snapshot, row_text
from codeteam2.deck import render


def test_team_box_milestones_follow_sessions_inside_the_box():
    snap = render_snapshot()
    snap["teams"][0]["milestones"] = [
        {"id": "1", "subject": "Ship the deck panel", "status": "completed"},
        {"id": "2", "subject": "Review the panel", "status": "in_progress"},
        {"id": "3", "subject": "Publish the panel", "status": "pending"},
    ]
    texts = [row_text(row) for row in render.render(snap, 120)]
    top, left, right = find_box(texts, "alpha · 3 sessions")
    box = []
    for text in texts[top:]:
        box.append(text[left:right + 1])
        if len(box) > 1 and box[-1].startswith("╰"):
            break
    body = "\n".join(box)
    assert all(len(line) == right - left + 1 and line.endswith(("│", "╮", "╯")) for line in box)
    assert "Coord-b" in body
    assert "milestones  1/3 done" in body
    assert "✓ Ship the deck panel" in body
    assert "◐ Review the panel" in body
    assert "○ Publish the panel" in body
    assert body.index("Coord-b") < body.index("milestones  1/3 done")
    assert body.index("milestones  1/3 done") < body.index("✓ Ship the deck panel")
    assert body.index("✓ Ship the deck panel") < body.index("◐ Review the panel")
    assert body.index("◐ Review the panel") < body.index("○ Publish the panel")


def test_team_box_without_milestones_matches_empty_list():
    snap = render_snapshot()
    empty = copy.deepcopy(snap)
    empty["teams"][0]["milestones"] = []

    without = render.render(snap, 120)
    assert without == render.render(empty, 120)
    assert "milestones" not in "\n".join(row_text(row) for row in without)
