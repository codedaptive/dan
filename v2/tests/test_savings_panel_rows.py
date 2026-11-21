import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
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


def one_team(total, tools, team="alpha"):
    return [{"day": "2026-11-20", "teams": [{"team": team, "total": total, "tools": tools}]}]


def every(rows):
    return rows


def team_row(rows):
    return rows[1]


def team_name(rows):
    return rows[1][0]


def ts_cell(rows):
    return rows[1][3]


def ts_text(rows):
    return rows[1][3][0].strip()


def total_and_ts_text(rows):
    return rows[1][1][0].strip(), rows[1][3][0].strip()


def team_row_text(rows):
    return "".join(text for text, _ in rows[1])


# (case, days, width, what of the rows is compared, its value)
CASES = [
    ("day and team rows with the contract's text and colours", DAYS, 80, every, [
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
    ]),
    *((f"no rows for {days!r}", days, 80, every, []) for days in (None, [], {}, "savings", 42)),
    ("a long team name cut to eleven characters and an ellipsis", one_team(0, {}, "abcdefghijklmnop"), 80,
     team_name, ("  abcdefghijk…", None)),
    ("rounding half up, never a negative zero", one_team(1250, {"ts": 1249, "tm": 12.5, "mr": -0.4}), 80, team_row, [
        ("  alpha       ", None), ("    1.3k", "green"), ("   ts ", "dim"), ("  1.2k", None),
        ("  tm ", "dim"), ("    13", None), ("  mr ", "dim"), ("     0", None)]),
    *((f"an invalid tool value {value!r}", one_team(0, {"ts": value}), 80, ts_cell, ("     ?", None))
      for value in (None, True, "12", float("nan"), float("inf"), -float("inf"))),
    *((f"a large integer {value}", one_team(value, {"ts": value}), 120, total_and_ts_text, (shown, shown))
      for value, shown in ((18014398509482049, "18014398509482.0k"), (-18014398509482049, "-18014398509482.0k"))),
    *((f"token format of {value!r}", one_team(0, {"ts": value}), 80, ts_text, shown)
      for value, shown in ((999, "999"), (1000, "1.0k"), (1250, "1.3k"), (1249, "1.2k"), (-1250, "-1.3k"),
                           (12.5, "13"), (float("inf"), "?"), (True, "?"))),
    # (10**400 - 1 + 50) // 100 = 10**398 tenths: 10**397 thousands and 0 tenths; the width keeps the cell whole.
    ("an integer too large for a float", one_team(0, {"ts": 10**400 - 1}), 1000, ts_text, "1" + "0" * 397 + ".0k"),
    ("a row longer than the width cut with an ellipsis", DAYS, 16, team_row_text, "  alpha        …"),
]


@pytest.mark.parametrize(("days", "width", "part", "expected"), [case[1:] for case in CASES],
                         ids=[case[0] for case in CASES])
def test_savings_panel_rows(days, width, part, expected):
    assert part(savings_panel_rows(days, width)) == expected

