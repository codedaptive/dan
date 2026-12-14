import copy
from pathlib import Path

import pytest

from conftest import integration_only
from dan.testing.deck import find_box, render_snapshot, row_text
from dan.deck.render import render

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


def no_team_box(texts):
    assert not any("beta · " in text and "╭" in text for text in texts)


def tasks_not_in_the_team_box(texts):
    team = "\n".join(box_lines(texts, "alpha · 3 sessions"))
    assert "Coord-b" in team
    for word in ("done", "Ship the deck panel", "Review the panel", "Publish the panel"):
        assert word not in team


# (team index, its sessions removed, the block's header, a further check of the screen)
BLOCKS = {"a down team with no sessions, without a team box": (1, True, "beta  1/3 done", no_team_box),
          "a halted team": (2, False, "gamma  1/3 done", None),
          "an up team, not in its team box": (0, False, "alpha  1/3 done", tasks_not_in_the_team_box)}


@pytest.mark.parametrize(("index", "no_sessions", "header", "check"), list(BLOCKS.values()), ids=list(BLOCKS))
def test_a_teams_milestones_show_as_a_block_in_the_panel(index, no_sessions, header, check):
    snap = render_snapshot()
    team = snap["teams"][index]
    if no_sessions:
        team["sessions"] = []
    team["milestones"] = copy.deepcopy(TASKS)
    texts = rendered(snap)
    if check:
        check(texts)
    box = box_lines(texts, "milestones")
    assert all(len(line) == len(box[0]) and line.endswith(("│", "╮", "╯")) for line in box)
    assert_block("\n".join(box), header)


def test_no_milestones_key_renders_the_same_as_empty_lists_and_shows_no_panel():
    snap = render_snapshot()
    empty = copy.deepcopy(snap)
    for team in empty["teams"]:
        team["milestones"] = []
    # The contract is the relation: no milestones key renders exactly as empty lists. The literal rows below anchor it.
    assert render.render(snap, 120) == render.render(empty, 120)
    for screen in (snap, empty):
        texts = [row_text(row) for row in render.render(screen, 120)]
        assert "milestones" not in "\n".join(texts)
        # Two rows of render_snapshot's screen, written from deck_golden_120.txt: the header and alpha's box title.
        assert texts[0].strip() == "CODETEAM DECK · 1 UP · 2 HALTED · 1 LANES WORKING · ▲ 2 ALERTS · 15:00"
        assert texts[8].startswith("╭─ alpha · 3 sessions ─") and "─ ● up · loop 5s ─╮ " in texts[8]


# Integration: it reads the golden file deck_golden_milestones_120.txt from disk.
@integration_only
def test_the_render_at_120_with_milestones_matches_the_golden_file():
    assert GOLDEN.exists(), f"{GOLDEN} is missing: the coder writes it from the finished render"
    got = "\n".join(row_text(row) for row in render.render(milestones_snapshot(), 120)) + "\n"
    assert got == GOLDEN.read_text(encoding="utf-8")
