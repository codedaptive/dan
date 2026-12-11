"""Test branch audit's v55 request backup classification."""

import json
from datetime import datetime

import pytest

from conftest import branch_team as team


@pytest.mark.parametrize("state,published_time,expected,expected_due", [
    ("live", "2026-01-01", [], []),
    ("folder", "2026-01-01", [], []),
    ("retired", "2026-01-01", [], []),
    ("no-record", "2026-01-01", [], []),
    ("published", "2026-01-01", ["refs/backup/req/z/rwt-item"], []),
    ("retired-published", "2026-01-01", ["refs/backup/req/z/rwt-item"], []),
    ("published-folder", "2026-01-01", [], []),
    ("published-live", "2026-01-01", [], []),
    ("published-other-zone", "2026-01-01", [], []),
    ("published", "2026-12-10T09:50:00-06:00", [], ["refs/backup/req/z/rwt-item"]),
    ("published", "2026-12-10T08:00:00-06:00", ["refs/backup/req/z/rwt-item"], []),
    ("published-live", "2026-12-10T09:50:00-06:00", [], []),
    ("published", "earlier", ["refs/backup/req/z/rwt-item"], []),
    ("published", None, ["refs/backup/req/z/rwt-item"], []),
    ("published", "2026-12-10T10:00:00-06:00", [], ["refs/backup/req/z/rwt-item"]),
    ("published", "2026-12-10T09:00:00-06:00", ["refs/backup/req/z/rwt-item"], []),
    ("published", "2026-12-10T10:01:00-06:00", ["refs/backup/req/z/rwt-item"], []),
], ids=["live", "folder", "retired", "no-record", "published", "retired-published",
        "published-folder", "published-live", "published-other-zone", "recent", "old", "recent-live",
        "unparseable", "missing", "now", "one-hour", "future"])
def test_branch_leftovers_v55_request_backup(runtime_codeteam, tmp_path, branch_git, monkeypatch,
                                              state, published_time, expected, expected_due):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            fixed = cls.fromisoformat("2026-12-10T10:00:00-06:00")
            return fixed.astimezone(tz) if tz is not None else fixed

    monkeypatch.setattr(runtime_codeteam, "datetime", FixedDateTime)
    wo_dir = tmp_path / "land" / "wo"
    wo_dir.mkdir(parents=True)
    record = {"wo": "item", "zone": "z", "tree": "/fixture/item", "branch": "wo/z/item", "tip": "a"}
    if state in {"live", "published-live"}:
        (wo_dir / "item.json").write_text(json.dumps(record))
    if state in {"retired", "retired-published"}:
        (wo_dir / "item.retired.json").write_text(json.dumps({**record, "retired": "2026-01-01"}))
    if state in {"folder", "published-folder"}:
        (tmp_path / "wo" / "z" / "item").mkdir(parents=True)
    if state in {"published", "retired-published", "published-folder", "published-live", "published-other-zone"}:
        row = {"commit": "c", "change_id": "x", "zone": "y" if state == "published-other-zone" else "z",
               "landed": "p", "wos": ["item"]}
        if published_time is not None:
            row["time"] = published_time
        (tmp_path / "land" / "v55-published.jsonl").write_text(json.dumps(row) + "\n")
    branch_git("", "", "a\trefs/backup/req/z/rwt-item\n")
    t = team({"land": {"v55": True}}, tmp_path)
    t.root = tmp_path
    result = runtime_codeteam.branch_leftovers(t, {"lanes": {}})
    assert result[1] == expected
    assert len(result) == 8
    assert result[7] == expected_due
