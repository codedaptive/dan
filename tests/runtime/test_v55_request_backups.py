"""Test branch audit's v55 request backup classification."""

import json

import pytest

from conftest import branch_team as team


@pytest.mark.parametrize("state,expected", [
    ("live", []),
    ("folder", []),
    ("retired", []),
    ("no-record", []),
    ("published", ["refs/backup/req/z/rwt-item"]),
    ("retired-published", ["refs/backup/req/z/rwt-item"]),
    ("published-folder", []),
    ("published-live", []),
    ("published-other-zone", []),
], ids=["live", "folder", "retired", "no-record", "published", "retired-published",
        "published-folder", "published-live", "published-other-zone"])
def test_branch_leftovers_v55_request_backup(runtime_codeteam, tmp_path, branch_git, state, expected):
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
        row = {"time": "2026-01-01", "commit": "c", "change_id": "x", "zone": "y" if state == "published-other-zone" else "z",
               "landed": "p", "wos": ["item"]}
        (tmp_path / "land" / "v55-published.jsonl").write_text(json.dumps(row) + "\n")
    branch_git("", "", "a\trefs/backup/req/z/rwt-item\n")
    t = team({"land": {"v55": True}}, tmp_path)
    t.root = tmp_path
    result = runtime_codeteam.branch_leftovers(t, {"lanes": {}})
    assert result[1] == expected
