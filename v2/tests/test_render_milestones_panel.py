import copy
from pathlib import Path

from conftest import integration_only
from deck_support import find_box, render_snapshot, row_text
from codeteam2.deck import render

TASKS = [
    {"id": "1", "subject": "Ship the deck panel", "status": "completed"},
    {"id": "2", "subject": "Review the panel", "status": "in_progress"},
    {"id": "3", "subject": "Publish the panel", "status": "pending"},
]

GOLDEN = Path(__file__).resolve().parent / "deck_golden_milestones_120.txt"


def milestones_snapshot():
    """render_snapshot() with milestones on alpha (up), beta (down, its one session removed so it has no team box)
    and gamma (HALTED), covering all four glyphs."""
    snap = render_snapshot()
    alpha, beta, gamma = snap["teams"]
    alpha["milestones"] = copy.deepcopy(TASKS) + [{"id": "4", "subject": "Archive the old box", "status": "deleted"}]
    beta["sessions"] = []
    beta["milestones"] = [{"id": "1", "subject": "Wire the guard", "status": "in_progress"},
                          {"id": "2", "subject": "Land the guard", "status": "pending"}]
    gamma["milestones"] = [{"id": "1", "subject": "Halt cleanly", "status": "completed"}]
    return snap


def box_lines(texts, title):
    """The lines of the first box titled `title`, from its top border to its bottom border."""
    top, left, right = find_box(texts, title)
    box = []
    for text in texts[top:]:
        box.append(text[left:right + 1])
        if len(box) > 1 and box[-1].startswith("╰"):
            return box
    raise AssertionError(f"box {title!r} has no bottom border")


def rendered(snap):
    return [row_text(row) for row in render.render(snap, 120)]


def assert_block(body, header):
    assert header in body
    assert body.index(header) < body.index("✓ Ship the deck panel")
    assert body.index("✓ Ship the deck panel") < body.index("◐ Review the panel")
    assert body.index("◐ Review the panel") < body.index("○ Publish the panel")


def test_a_down_team_with_no_sessions_shows_its_block_in_the_panel_without_a_team_box():
    snap = render_snapshot()
    beta = snap["teams"][1]
    beta["sessions"] = []
    beta["milestones"] = copy.deepcopy(TASKS)
    texts = rendered(snap)
    assert not any("beta · " in text and "╭" in text for text in texts)
    box = box_lines(texts, "milestones")
    assert all(len(line) == len(box[0]) and line.endswith(("│", "╮", "╯")) for line in box)
    assert_block("\n".join(box), "beta  1/3 done")


def test_a_halted_team_shows_its_block_in_the_panel():
    snap = render_snapshot()
    snap["teams"][2]["milestones"] = copy.deepcopy(TASKS)
    box = box_lines(rendered(snap), "milestones")
    assert all(len(line) == len(box[0]) and line.endswith(("│", "╮", "╯")) for line in box)
    assert_block("\n".join(box), "gamma  1/3 done")


def test_an_up_teams_milestones_are_in_the_panel_not_in_its_team_box():
    snap = render_snapshot()
    snap["teams"][0]["milestones"] = copy.deepcopy(TASKS)
    texts = rendered(snap)
    team = "\n".join(box_lines(texts, "alpha · 3 sessions"))
    assert "Coord-b" in team
    assert "done" not in team
    assert "Ship the deck panel" not in team
    assert "Review the panel" not in team
    assert "Publish the panel" not in team
    box = box_lines(texts, "milestones")
    assert all(len(line) == len(box[0]) and line.endswith(("│", "╮", "╯")) for line in box)
    assert_block("\n".join(box), "alpha  1/3 done")


def test_no_milestones_key_renders_the_same_as_empty_lists_and_shows_no_panel():
    snap = render_snapshot()
    empty = copy.deepcopy(snap)
    for team in empty["teams"]:
        team["milestones"] = []
    without = render.render(snap, 120)
    assert without == render.render(empty, 120)
    assert "milestones" not in "\n".join(row_text(row) for row in without)


# Integration: it reads the golden file deck_golden_milestones_120.txt from disk.
@integration_only
def test_the_render_at_120_with_milestones_matches_the_golden_file():
    assert GOLDEN.exists(), f"{GOLDEN} is missing: the coder writes it from the finished render"
    got = "\n".join(row_text(row) for row in render.render(milestones_snapshot(), 120)) + "\n"
    assert got == GOLDEN.read_text(encoding="utf-8")
