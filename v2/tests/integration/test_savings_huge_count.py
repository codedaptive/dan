import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from codeteam2.deck.read_savings import read_savings  # noqa: E402
from codeteam2.deck.savings_by_day import savings_by_day  # noqa: E402
from codeteam2.deck.savings_panel_rows import savings_panel_rows  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_huge_integer_from_savings_file_renders_total_and_tool_without_overflow(tmp_path):
    path = tmp_path / "tessera" / "savings.jsonl"
    path.parent.mkdir()
    path.write_text(json.dumps({"session": "Coord-a", "time": "2026-11-20T12:00:00Z", "folder": "/x",
                                "output_tokens": 1, "baseline_tokens": 10**400}) + "\n")
    now = datetime(2026, 11, 20, 12, tzinfo=timezone.utc).timestamp()
    days = savings_by_day(read_savings(tmp_path), [], now, tz=timezone.utc)
    # The saving is 10**400 - 1: worked by hand, (10**400 + 49) // 100 = 10**398 tenths, so "1", 397 zeros, ".0k".
    thousands = "1" + "0" * 397 + ".0k"
    row = savings_panel_rows(days, 1000)[1]
    assert row == [("  other       ", None), (" " + thousands, "green"), ("   ts ", "dim"), (thousands, None),
                   ("  cctao ", "dim"), ("     -", None), (" ccwuji ", "dim"), ("     -", None)]
