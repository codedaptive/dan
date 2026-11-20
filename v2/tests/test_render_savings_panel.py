from pathlib import Path

from test_deck import find_box, render_snapshot, row_text
from codeteam2.deck import render


GOLDEN = Path(__file__).resolve().parent / "deck_golden_120.txt"
SAVINGS_GOLDEN = Path(__file__).resolve().parent / "deck_golden_savings_120.txt"


def savings_snapshot():
    snap = render_snapshot()
    snap["savings"] = [
        {"day": "2026-11-20", "teams": [
            {"team": "alpha", "total": 1500, "tools": {"ts": 1200, "mr": 300}},
            {"team": "other", "total": -5300, "tools": {"tm": -5300}},
        ]},
        {"day": "2026-11-19", "teams": []},
        {"day": "2026-11-18", "teams": []},
        {"day": "2026-11-17", "teams": []},
        {"day": "2026-11-16", "teams": []},
        {"day": "2026-11-15", "teams": []},
        {"day": "2026-11-14", "teams": []},
    ]
    return snap


def test_savings_box_sits_directly_below_halted_box():
    texts = [row_text(row) for row in render.render(savings_snapshot(), 120)]
    halted_top, left, right = find_box(texts, "halted")
    savings_top, savings_left, savings_right = find_box(texts, "tokens saved (upper bound)")
    halted_bottom = next(y for y in range(halted_top + 1, len(texts))
                         if texts[y][left] == "╰" and texts[y][right] == "╯")
    assert (savings_left, savings_right) == (left, right)
    assert savings_top == halted_bottom + 1


def test_no_savings_key_matches_the_original_golden():
    snap = render_snapshot()
    assert "savings" not in snap
    assert GOLDEN.exists()
    got = "\n".join(row_text(row) for row in render.render(snap, 120)) + "\n"
    assert got == GOLDEN.read_text(encoding="utf-8")


def test_the_render_at_120_with_savings_matches_the_golden_file():
    assert SAVINGS_GOLDEN.exists(), f"{SAVINGS_GOLDEN} is missing: the coder writes it from the finished render"
    got = "\n".join(row_text(row) for row in render.render(savings_snapshot(), 120)) + "\n"
    assert got == SAVINGS_GOLDEN.read_text(encoding="utf-8")
