"""Close only the open findings named by the published change."""
import importlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_close_fixes")


def test_close_open_findings_and_remove_only_change(pending):
    pending.record = {"change": ["f#1", "f#2", "f#3"], "other": ["f#4"]}
    cl.find_finding.side_effect = lambda team, fid: {
        "f#1": {"state": "open"},
        "f#2": {"state": "closed"},
    }.get(fid)
    assert cl.close_fixes(pending.team, "change", "target") == ["f#1"]
    cl.update_finding.assert_called_once_with(
        pending.team, "f#1", state="closed", fixed_by="change", closed="the-time")
    assert pending.record == {"other": ["f#4"]}
    cl.save_record.assert_called_once()


def test_legacy_id_closes_when_commit_is_not_ancestor(pending, monkeypatch):
    pending.record = {"change": ["f#1", "f#2"], "commit/new": ["f#2"]}
    pending.team.repo = "repo"
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=1)))

    assert cl.close_fixes(pending.team, "change", "target") == ["f#1"]
    assert pending.record == {"change": ["f#2"], "commit/new": ["f#2"]}
    cl.git.assert_called_once_with("repo", "merge-base", "--is-ancestor", "new", "target", check=False)


def test_absent_entry_does_not_write(tmp_path, monkeypatch):
    save = Mock()
    monkeypatch.setattr(cl, "save_record", save)
    assert cl.close_fixes(SimpleNamespace(dir=tmp_path), "missing", "target") == []
    save.assert_not_called()


@pytest.fixture
def pending(monkeypatch):
    data = SimpleNamespace(record={}, events=[], locked=False)
    path = Mock()
    path.is_file.return_value = True

    def read():
        data.events.append(("read", data.locked, json.loads(json.dumps(data.record))))
        return json.dumps(data.record)

    def save(_path, record):
        data.events.append(("save", data.locked, json.loads(json.dumps(record))))
        data.record = json.loads(json.dumps(record))

    class Lock:
        def __init__(self, team):
            pass

        def __enter__(self):
            data.locked = True
            data.events.append("lock")

        def __exit__(self, *args):
            data.locked = False
            data.events.append("unlock")

    path.read_text.side_effect = read
    directory = MagicMock()
    directory.__truediv__.return_value = path
    data.team = SimpleNamespace(dir=directory)
    monkeypatch.setattr(cl, "FindingsLock", Lock)
    monkeypatch.setattr(cl, "save_record", Mock(side_effect=save))
    monkeypatch.setattr(cl, "find_finding", Mock(return_value={"state": "open"}))
    monkeypatch.setattr(cl, "update_finding", Mock())
    monkeypatch.setattr(cl, "close_slow_followups", Mock())
    monkeypatch.setattr(cl, "load_slow_tests", Mock(return_value=[]))
    monkeypatch.setattr(cl, "now", lambda: "the-time")
    return data


@pytest.mark.parametrize("ids, operation, failure, message", [
    pytest.param(["f#1", "f#2"], "update_finding", [None, OSError("update failed")], "update failed", id="update"),
    pytest.param(["slow#2"], "close_slow_followups", OSError("slow failed"), "slow failed", id="slow"),
])
def test_closure_failure_keeps_pending_entry(pending, ids, operation, failure, message):
    pending.record = {"change": list(ids), "other": ["f#3"]}
    getattr(cl, operation).side_effect = failure
    with pytest.raises(OSError, match=message):
        cl.close_fixes(pending.team, "change", "target")
    assert pending.record == {"change": ids, "other": ["f#3"]}


def test_retry_after_partial_update_closes_remaining(pending):
    pending.record = {"change": ["f#1", "f#2"], "other": ["f#3"]}
    findings = {"f#1": {"state": "open"}, "f#2": {"state": "open"}}
    failed = []
    cl.find_finding.side_effect = lambda team, fid: findings.get(fid)

    def update(team, fid, **fields):
        if fid == "f#2" and not failed:
            failed.append(fid)
            raise OSError("update failed")
        findings[fid].update(fields)

    cl.update_finding.side_effect = update
    with pytest.raises(OSError, match="update failed"):
        cl.close_fixes(pending.team, "change", "target")
    assert cl.close_fixes(pending.team, "change", "target") == ["f#2"]
    assert findings["f#2"]["state"] == "closed"
    assert pending.record == {"other": ["f#3"]}


def test_mixed_closures_finish_before_pending_entry_is_removed(pending):
    pending.record = {"change": ["slow#2", "f#1", "slow#4"], "other": ["f#3"]}

    def update(team, fid, **fields):
        pending.events.append(("update", pending.locked, fid, fields))

    def close_slow(team, record, timestamp):
        pending.events.append(("slow", pending.locked, record, timestamp))

    def load_slow(team):
        pending.events.append("load")
        return [{"id": "slow#2", "state": "closed", "closed_by": "change"},
                {"id": "slow#4", "state": "closed", "closed_by": "change"}]

    cl.update_finding.side_effect = update
    cl.close_slow_followups.side_effect = close_slow
    cl.load_slow_tests.side_effect = load_slow
    assert cl.close_fixes(pending.team, "change", "target") == ["f#1", "slow#2", "slow#4"]
    events = pending.events
    assert events[:3] == [
        "lock", ("read", True, {"change": ["slow#2", "f#1", "slow#4"], "other": ["f#3"]}), "unlock",
    ]
    update = ("update", False, "f#1", {"state": "closed", "fixed_by": "change", "closed": "the-time"})
    slow = ("slow", False, {"wo": "change", "slow_fixes": ["slow#2", "slow#4"]}, "the-time")
    read = ("read", True, {"change": ["slow#2", "f#1", "slow#4"], "other": ["f#3"]})
    save = ("save", True, {"other": ["f#3"]})
    assert events.index(update) < events.index(slow) < events.index("load")
    assert events.index(slow) < events.index(save)
    assert events.index(read, 2) < events.index(save)
    assert [event for event in events if event == read] == [read, read]
    cl.save_record.assert_called_once()


def test_ids_added_during_closure_remain_pending(pending):
    pending.record = {"change": ["f#1"], "other": ["f#3"]}

    seen = []

    def update(team, fid, **fields):
        seen.append(json.loads(json.dumps(pending.record)))
        pending.record.setdefault("change", []).append("f#9")

    cl.update_finding.side_effect = update
    assert cl.close_fixes(pending.team, "change", "target") == ["f#1"]
    assert seen == [{"change": ["f#1"], "other": ["f#3"]}]
    assert pending.record == {"change": ["f#9"], "other": ["f#3"]}


def test_entry_removed_concurrently_is_not_written(pending):
    pending.record = {"change": ["f#1"], "other": ["f#3"]}

    def update(team, fid, **fields):
        pending.record.pop("change", None)

    cl.update_finding.side_effect = update
    assert cl.close_fixes(pending.team, "change", "target") == ["f#1"]
    assert pending.record == {"other": ["f#3"]}
    cl.save_record.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
