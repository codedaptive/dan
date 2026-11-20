import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.read_savings import read_savings  # noqa: E402
from codeteam2.deck.savings_by_day import savings_by_day  # noqa: E402
from codeteam2.deck.savings_panel_rows import savings_panel_rows  # noqa: E402


DAYS = [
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


def test_day_and_team_rows_have_the_contract_text_and_colours():
    assert savings_panel_rows(DAYS, 80) == [
        [("2026-11-20", "bold")],
        [("  alpha       ", None), ("    1.5k", "green"), ("   ts ", "dim"), ("  1.2k", None),
         ("  tm ", "dim"), ("     -", None), ("  mr ", "dim"), ("   300", None)],
        [("  other       ", None), ("   -5.3k", "salmon"), ("   ts ", "dim"), ("     -", None),
         ("  tm ", "dim"), (" -5.3k", None), ("  mr ", "dim"), ("     -", None)],
        [("2026-11-19", "bold")],
        [("2026-11-18", "bold")],
        [("2026-11-17", "bold")],
        [("2026-11-16", "bold")],
        [("2026-11-15", "bold")],
        [("2026-11-14", "bold")],
    ]


@pytest.mark.parametrize("days", [None, [], {}, "savings", 42])
def test_no_rows_for_missing_empty_or_non_list(days):
    assert savings_panel_rows(days, 80) == []


def test_long_team_name_is_cut_to_eleven_characters_and_ellipsis():
    days = [{"day": "2026-11-20", "teams": [
        {"team": "abcdefghijklmnop", "total": 0, "tools": {}}
    ]}]
    assert savings_panel_rows(days, 80)[1][0] == ("  abcdefghijk…", None)


def test_token_rounding_is_half_up_and_never_prints_negative_zero():
    days = [{"day": "2026-11-20", "teams": [
        {"team": "alpha", "total": 1250, "tools": {"ts": 1249, "tm": 12.5, "mr": -0.4}}
    ]}]
    assert savings_panel_rows(days, 80)[1] == [
        ("  alpha       ", None), ("    1.3k", "green"), ("   ts ", "dim"), ("  1.2k", None),
        ("  tm ", "dim"), ("    13", None), ("  mr ", "dim"), ("     0", None),
    ]


@pytest.mark.parametrize("value", [None, True, "12", float("nan"), float("inf"), -float("inf")])
def test_invalid_tool_values_render_as_question_mark(value):
    days = [{"day": "2026-11-20", "teams": [
        {"team": "alpha", "total": 0, "tools": {"ts": value}}
    ]}]
    assert savings_panel_rows(days, 80)[1][3] == ("     ?", None)


def test_huge_integer_from_savings_file_renders_total_and_tool_without_overflow(tmp_path):
    path = tmp_path / "tessera" / "savings.jsonl"
    path.parent.mkdir()
    path.write_text(json.dumps({"time": "2026-11-20T12:00:00Z", "folder": "/x",
                                "output_tokens": 1, "baseline_tokens": 10**400}) + "\n")
    now = datetime(2026, 11, 20, 12, tzinfo=timezone.utc).timestamp()
    days = savings_by_day(read_savings(tmp_path), [], now, tz=timezone.utc)
    # The saving is 10**400 - 1: worked by hand, (10**400 + 49) // 100 = 10**398 tenths, so "1", 397 zeros, ".0k".
    thousands = "1" + "0" * 397 + ".0k"
    row = savings_panel_rows(days, 1000)[1]
    assert row == [("  other       ", None), (" " + thousands, "green"), ("   ts ", "dim"), (thousands, None),
                   ("  tm ", "dim"), ("     -", None), ("  mr ", "dim"), ("     -", None)]


@pytest.mark.parametrize("value, expected", [
    (18014398509482049, "18014398509482.0k"),
    (-18014398509482049, "-18014398509482.0k"),
])
def test_large_integer_rounds_half_up_without_float_precision_loss(value, expected):
    days = [{"day": "2026-11-20", "teams": [
        {"team": "alpha", "total": value, "tools": {"ts": value}}
    ]}]
    row = savings_panel_rows(days, 120)[1]
    assert row[1][0].strip() == expected
    assert row[3][0].strip() == expected


@pytest.mark.parametrize("value, expected", [
    (999, "999"), (1000, "1.0k"), (1250, "1.3k"), (1249, "1.2k"),
    (-1250, "-1.3k"), (12.5, "13"), (float("inf"), "?"), (True, "?"),
])
def test_existing_token_formats_are_unchanged(value, expected):
    days = [{"day": "2026-11-20", "teams": [
        {"team": "alpha", "total": 0, "tools": {"ts": value}}
    ]}]
    assert savings_panel_rows(days, 80)[1][3][0].strip() == expected


def test_row_longer_than_width_is_cut_with_ellipsis():
    rows = savings_panel_rows(DAYS, 16)
    assert "".join(text for text, _ in rows[1]) == "  alpha        …"
