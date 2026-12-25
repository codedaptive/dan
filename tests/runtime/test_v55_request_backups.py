# codechi:test zit
"""Test branch audit's v55 request backup classification."""

import json
from datetime import datetime

import pytest

from branch_cases import branch_team as team


@pytest.mark.parametrize("state,published_time,expected,expected_due", [
    ("live", "2026-01-01", [], []),
    ("folder", "2026-01-01", [], []),
    ("retired", "2026-01-01", [], []),
    ("no-record", "2026-01-01", [], []),
    ("published", "2026-01-01", [], []),
    ("retired-published", "2026-01-01", [], []),
    ("published-folder", "2026-01-01", [], []),
    ("published-live", "2026-01-01", [], []),
    ("published-other-zone", "2026-01-01", [], []),
    ("published", "2026-12-10T09:50:00-06:00", [], ["refs/backup/req/z/rwt-item"]),
    ("published", "2026-12-10T08:00:00-06:00", [], []),
    ("published-live", "2026-12-10T09:50:00-06:00", [], []),
    ("published", "earlier", [], []),
    ("published", None, [], []),
    ("published", "2026-12-10T10:00:00-06:00", [], ["refs/backup/req/z/rwt-item"]),
    ("published", "2026-12-10T09:00:00-06:00", [], []),
    ("published", "2026-12-10T10:01:00-06:00", [], []),
], ids=["live", "folder", "retired", "no-record", "published", "retired-published",
        "published-folder", "published-live", "published-other-zone", "recent", "old", "recent-live",
        "unparseable", "missing", "now", "one-hour", "future"])
def test_branch_leftovers_v55_request_backup(runtime_session, tmp_path, branch_git, monkeypatch,
                                              state, published_time, expected, expected_due):
    runtime_session.ports.clock.sleep(datetime.fromisoformat("2026-12-10T10:00:00-06:00").timestamp())
    wo_dir = tmp_path / "land" / "wo"
    runtime_session.ports.files.ensure_folder(wo_dir)
    record = {"wo": "item", "zone": "z", "tree": "/fixture/item", "branch": "wo/z/item", "tip": "a"}
    if state in {"live", "published-live"}:
        runtime_session.ports.files.write_text((wo_dir / "item.json"), json.dumps(record))
    if state in {"retired", "retired-published"}:
        runtime_session.ports.files.write_text((wo_dir / "item.retired.json"), json.dumps({**record, "retired": "2026-01-01"}))
    if state in {"folder", "published-folder"}:
        runtime_session.ports.files.ensure_folder((tmp_path / "wo" / "z" / "item"))
    if state in {"published", "retired-published", "published-folder", "published-live", "published-other-zone"}:
        row = {"commit": "c", "change_id": "x", "zone": "y" if state == "published-other-zone" else "z",
               "landed": "p", "wos": ["item"]}
        if published_time is not None:
            row["time"] = published_time
        runtime_session.ports.files.write_text((tmp_path / "land" / "v55-published.jsonl"), json.dumps(row) + "\n")
    branch_git("", "", "a\trefs/backup/req/z/rwt-item\n")
    t = team({"land": {"enabled": True}}, tmp_path)
    t.root = tmp_path
    result = runtime_session.branch_leftovers(t, {"lanes": {}})
    assert result[1] == expected
    assert len(result) == 8
    assert result[7] == expected_due
