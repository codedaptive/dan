"""Unit contracts for the approval store: approval_files, zone_approvals, approval_record, approved_commit and
mark_approval_published."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_approval_record", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})

TEAM = SimpleNamespace(dir=Path("team"))
FOLDER = Path("team/approvals")


def test_approval_files_reads_each_json_object_in_name_order(monkeypatch):
    contents = {"c.json": '{"commit_id":"C"}', "a.json": '{"commit_id":"A"}', "bad.json": "not json",
                "list.json": "[]", "null.json": "null", "gone.json": FileNotFoundError(), "denied.json": PermissionError()}

    def read(path):
        if isinstance(contents[path.name], Exception):
            raise contents[path.name]
        return contents[path.name]

    monkeypatch.setattr(Path, "glob", lambda self, pattern: iter(self / name for name in contents) if pattern == "*.json" else iter(()))
    monkeypatch.setattr(Path, "read_text", read)
    assert cl.approval_files(TEAM) == [(FOLDER / "a.json", {"commit_id": "A"}), (FOLDER / "c.json", {"commit_id": "C"})]


RECORDS = {
    "app": {"commit_id": "A1", "zone": "app"},
    "app-published": {"commit_id": "A0", "zone": "app", "published": True},
    "web": {"commit_id": "W1", "zone": "web"},
    "old-at-A1": {"change_id": "ch1", "commit_id": "A1"},
    "old-at-A0": {"change_id": "ch0", "commit_id": "A0"},
}


@pytest.mark.parametrize("zone, commit, expected", [
    pytest.param("app", "A1", ["app", "old-at-A1"], id="zone-and-old-form-at-commit"),
    pytest.param("app", None, ["app"], id="no-commit-no-old-form"),
    pytest.param("app", "A0", ["app", "old-at-A0"], id="published-left-out"),
    pytest.param("web", "A1", ["web", "old-at-A1"], id="old-form-matches-any-zone-at-its-commit"),
    pytest.param("orc", "X", [], id="none"),
])
def test_zone_approvals(monkeypatch, zone, commit, expected):
    monkeypatch.setattr(cl, "approval_files", Mock(return_value=[(FOLDER / f"{name}.json", record) for name, record in RECORDS.items()]))
    assert cl.zone_approvals(TEAM, zone, commit) == [(FOLDER / f"{name}.json", RECORDS[name]) for name in expected]
    cl.approval_files.assert_called_once_with(TEAM)


@pytest.mark.parametrize("records, expected", [
    pytest.param([{"commit_id": "48cc", "zone": "app", "approved": "2026-12-09T18:40:00+00:00", "how": "review", "previous": None},
                  {"commit_id": "5c94", "zone": "app", "approved": "2026-12-09T18:40:00+00:00", "how": "re-record", "previous": "48cc"}], "5c94", id="chain-same-second"),
    pytest.param([{"commit_id": "c1", "zone": "app", "approved": "2026-12-09T18:40:00+00:00", "how": "review", "previous": None},
                  {"commit_id": "c3", "zone": "app", "approved": "2026-12-09T18:40:00+00:00", "how": "re-record", "previous": "c2", "landed": "c1"}], "c3", id="landed-link-same-second"),
    pytest.param([{"commit_id": "48cc", "zone": "app", "approved": "2026-12-09T18:41:00+00:00", "how": "review", "previous": None},
                  {"commit_id": "5c94", "zone": "app", "approved": "2026-12-09T18:40:00+00:00", "how": "re-record", "previous": "48cc"}], "5c94", id="chain-over-clock"),
    pytest.param([{"commit_id": "early", "zone": "app", "approved": "2026-11-23T10:00:00+00:00"},
                  {"commit_id": "late", "zone": "app", "approved": "2026-11-23T11:30:00+01:00"}], "late", id="newest"),
    pytest.param([{"commit_id": "late", "zone": "app", "approved": "2026-11-23T10:00:00+00:00"},
                  {"commit_id": "early", "zone": "app", "approved": "2026-11-23T11:30:00+02:00"}], "late", id="newest-across-offsets"),
    pytest.param([{"commit_id": "unreadable", "zone": "app", "approved": "earlier"},
                  {"commit_id": "readable", "zone": "app", "approved": "2026-11-23T10:00:00+00:00"}], "readable", id="unreadable-last"),
    pytest.param([{"commit_id": "missing", "zone": "app"},
                  {"commit_id": "readable", "zone": "app", "approved": "2026-11-23T10:00:00+00:00"}], "readable", id="missing-last"),
    pytest.param([{"commit_id": "old", "change_id": "ch", "approved": "2026-11-24T10:00:00+00:00"},
                  {"commit_id": "zone", "zone": "app", "approved": "2026-11-23T10:00:00+00:00"}], "zone", id="zone-before-old-form"),
    pytest.param([{"commit_id": "old", "change_id": "ch", "approved": "earlier"}], "old", id="old-form-alone"),
    pytest.param([], None, id="none"),
])
def test_approval_record_and_approved_commit(monkeypatch, records, expected):
    monkeypatch.setattr(cl, "zone_approvals", Mock(return_value=[(FOLDER / f"{r['commit_id']}.json", r) for r in records]))
    record = cl.approval_record(TEAM, "app", "C")
    assert (record or {}).get("commit_id") == expected
    assert cl.approved_commit(TEAM, "app", "C") == expected
    assert cl.zone_approvals.call_args_list == [call(TEAM, "app", "C")] * 2


@pytest.mark.parametrize("commit, expected", [
    pytest.param("A1", [call(FOLDER / "A1.json", {"commit_id": "A1", "zone": "app", "how": "review", "published": True})], id="matching-commit-only"),
    pytest.param("A9", [], id="no-matching-commit"),
])
def test_mark_approval_published_marks_only_the_record_at_commit(monkeypatch, commit, expected):
    first, second = {"commit_id": "A1", "zone": "app", "how": "review"}, {"commit_id": "A2", "zone": "app"}
    monkeypatch.setattr(cl, "zone_approvals", Mock(return_value=[(FOLDER / "A1.json", first), (FOLDER / "A2.json", second)]))
    monkeypatch.setattr(cl, "save_record", Mock())
    cl.mark_approval_published(TEAM, "app", commit)
    assert cl.save_record.call_args_list == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
