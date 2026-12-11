from datetime import datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.render_tables import render_tables


def test_render_tables_window_totals_and_zero_lead_omission():
    start = datetime(2026, 11, 18, tzinfo=timezone.utc)
    end = datetime(2026, 11, 19, tzinfo=timezone.utc)
    counts = {
        "window": [start, end], "sources": [], "orc": ["orc"], "designer": ["Designer-Demo"],
        "messages": {"store": {"orc_to_designer": 2, "designer_to_orc": 3},
                     "logs": {"orc_to_designer": 4, "designer_to_orc": 5}},
        "sessions": [
            {"label": "active", "path": "active.jsonl",
             "lead": {"briefs": 2, "handbacks": 1, "rework": 1},
             "tokens": {"input": 1234, "output": 20, "cache_read": 3000, "cache_write": 40, "calls": 2},
             "subagents": {"request-lead": {"count": 1, "tokens": {"input": 5000, "output": 6, "cache_read": 7, "cache_write": 8, "calls": 1}}}},
            {"label": "quiet", "path": "quiet.jsonl",
             "lead": {"briefs": 0, "handbacks": 0, "rework": 0},
             "tokens": {"input": 10, "output": 0, "cache_read": 0, "cache_write": 0, "calls": 1},
             "subagents": {}},
        ],
    }
    text = render_tables(counts)
    assert "2026-11-18T00:00:00" in text
    assert "2026-11-19T00:00:00" in text
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in text.splitlines() if "|" in line]
    assert any(row[0].lower() == "total" and row[1:] == ["2", "1", "1"] for row in rows)
    assert any(row[0].lower() == "total" and row[1:] == ["1,244", "20", "3,000", "40", "3"] for row in rows)
    assert any("5,000" in row and "request-lead" in row for row in rows)
    assert not any("quiet" in row and row[1:] == ["0", "0", "0"] for row in rows)
    assert any("quiet" in row for row in rows)
