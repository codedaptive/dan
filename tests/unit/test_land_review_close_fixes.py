# codechi:test zit
"""Close only the open findings named by the published change."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.review.closure as subject
import pytest
from dan.adapters.files import LocalFiles
from dan.testing.landing_jobs import isolate
from landing_cases import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "extra_ids, findings_text, remaining, diagnostics",
    [
        pytest.param(
            ["kwokuolwxszlynvrskopnztuqwkuqmul#1"], "not JSON",
            ["kwokuolwxszlynvrskopnztuqwkuqmul#1"],
            [("kwokuolwxszlynvrskopnztuqwkuqmul#1", "unreadable")],
            id="unreadable-findings-file",
        ),
        pytest.param(
            ["kwokuolwxszlynvrskopnztuqwkuqmul#1"], {},
            ["kwokuolwxszlynvrskopnztuqwkuqmul#1"],
            [("kwokuolwxszlynvrskopnztuqwkuqmul#1", "unreadable")],
            id="findings-path-not-a-file",
        ),
        pytest.param(
            ["kwokuolwxszlynvrskopnztuqwkuqmul#1", "kwokuolwxszlynvrskopnztuqwkuqmul#2"],
            '[{"id":"kwokuolwxszlynvrskopnztuqwkuqmul#1","state":"closed"},'
            '{"id":"kwokuolwxszlynvrskopnztuqwkuqmul#2","state":"dropped"}]',
            ["kwokuolwxszlynvrskopnztuqwkuqmul#1", "kwokuolwxszlynvrskopnztuqwkuqmul#2"],
            [("kwokuolwxszlynvrskopnztuqwkuqmul#1", "not open"),
             ("kwokuolwxszlynvrskopnztuqwkuqmul#2", "not open")],
            id="not-open",
        ),
        pytest.param(
            ["kwokuolwxszlynvrskopnztuqwkuqmul#1"], None,
            ["kwokuolwxszlynvrskopnztuqwkuqmul#1"],
            [("kwokuolwxszlynvrskopnztuqwkuqmul#1", "missing")],
            id="missing",
        ),
        pytest.param([], None, [], [], id="open-closed-and-dropped"),
    ],
)
def test_close_open_findings_and_remove_only_change(
    ports, tmp_path, monkeypatch, capsys, extra_ids, findings_text, remaining, diagnostics
):
    ports.files = LocalFiles()
    for name in ("FindingsLock", "find_finding", "update_finding", "save_record", "now"):
        monkeypatch.setattr(ports, name, None)
    team = SimpleNamespace(dir=tmp_path)
    change = "swlpwmluusswuvozptnomwrlzymvuxnz"
    fixes = tmp_path / "v55-fixes.json"
    findings = tmp_path / "findings"
    findings.mkdir()
    (findings / "f.json").write_text('[{"id":"f#1","state":"open"}]')
    if findings_text == {}:
        (findings / "kwokuolwxszlynvrskopnztuqwkuqmul.json").mkdir()
    elif findings_text is not None:
        (findings / "kwokuolwxszlynvrskopnztuqwkuqmul.json").write_text(findings_text)
    ids = ["f#1", *extra_ids]
    fixes.write_text(json.dumps({change: ids, "commit/abc": ids, "commit/def": ids, "other": ["f#4"]}))

    assert subject.close_fixes(ports, team, change, "target", squash="abc") == ["f#1"]
    closed = json.loads((findings / "f.json").read_text())
    assert closed[0]["state"] == "closed"
    assert closed[0]["fixed_by"] == change
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == len(diagnostics)
    for fid, reason in diagnostics:
        matching = [line for line in lines if fid in line]
        assert len(matching) == 1
        assert reason in matching[0]
    expected = {"other": ["f#4"]}
    if remaining:
        expected.update({change: remaining, "commit/abc": remaining, "commit/def": remaining})
    assert json.loads(fixes.read_text()) == expected


def test_legacy_id_closes_when_commit_is_not_ancestor(ports, pending, monkeypatch):
    pending.record = {"change": ["f#1", "f#2"], "commit/new": ["f#2"]}
    pending.team.repo = "repo"
    monkeypatch.setattr(ports, "git", Mock(return_value=SimpleNamespace(returncode=1)))

    assert subject.close_fixes(ports, pending.team, "change", "target") == ["f#1"]
    assert pending.record == {"change": ["f#2"], "commit/new": ["f#2"]}
    ports.git.assert_called_once_with("repo", "merge-base", "--is-ancestor", "new", "target", check=False)


def test_absent_entry_does_not_write(ports, tmp_path, monkeypatch):
    save = Mock()
    monkeypatch.setattr(ports, "save_record", save)
    assert subject.close_fixes(ports, SimpleNamespace(dir=tmp_path), "missing", "target") == []
    save.assert_not_called()


@pytest.fixture
def pending(ports, monkeypatch, tmp_path):
    data = SimpleNamespace(record={}, events=[], locked=False)
    path = tmp_path / "v55-fixes.json"
    ports.files.write_text(path, "{}")

    def read(actual):
        assert actual == path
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

    monkeypatch.setattr(ports.files, "read_text", read)
    data.team = SimpleNamespace(dir=tmp_path)
    monkeypatch.setattr(ports, "FindingsLock", Lock)
    monkeypatch.setattr(ports, "save_record", Mock(side_effect=save))
    monkeypatch.setattr(ports, "find_finding", Mock(return_value={"state": "open"}))
    monkeypatch.setattr(ports, "update_finding", Mock())
    monkeypatch.setattr(ports, "close_slow_followups", Mock())
    monkeypatch.setattr(ports, "load_slow_tests", Mock(return_value=[]))
    monkeypatch.setattr(ports, "now", lambda: "the-time")
    return data


@pytest.mark.parametrize(
    "ids, operation, failure, message",
    [
        pytest.param(["f#1", "f#2"], "update_finding", [None, OSError("update failed")], "update failed", id="update"),
        pytest.param(["slow#2"], "close_slow_followups", OSError("slow failed"), "slow failed", id="slow"),
    ],
)
def test_closure_failure_keeps_pending_entry(ports, pending, ids, operation, failure, message):
    pending.record = {"change": list(ids), "other": ["f#3"]}
    getattr(ports, operation).side_effect = failure
    with pytest.raises(OSError, match=message):
        subject.close_fixes(ports, pending.team, "change", "target")
    assert pending.record == {"change": ids, "other": ["f#3"]}


def test_retry_after_partial_update_closes_remaining(ports, pending):
    pending.record = {"change": ["f#1", "f#2"], "other": ["f#3"]}
    findings = {"f#1": {"state": "open"}, "f#2": {"state": "open"}}
    failed = []
    ports.find_finding.side_effect = lambda team, fid: findings.get(fid)

    def update(team, fid, **fields):
        if fid == "f#2" and not failed:
            failed.append(fid)
            raise OSError("update failed")
        findings[fid].update(fields)

    ports.update_finding.side_effect = update
    with pytest.raises(OSError, match="update failed"):
        subject.close_fixes(ports, pending.team, "change", "target")
    assert subject.close_fixes(ports, pending.team, "change", "target") == ["f#2"]
    assert findings["f#2"]["state"] == "closed"
    assert pending.record == {"other": ["f#3"]}


def test_mixed_closures_finish_before_pending_entry_is_removed(ports, pending):
    pending.record = {"change": ["slow#2", "f#1", "slow#4"], "other": ["f#3"]}

    def update(team, fid, **fields):
        pending.events.append(("update", pending.locked, fid, fields))

    def close_slow(team, record, timestamp):
        pending.events.append(("slow", pending.locked, record, timestamp))

    def load_slow(team):
        pending.events.append("load")
        return [
            {"id": "slow#2", "state": "closed", "closed_by": "change"},
            {"id": "slow#4", "state": "closed", "closed_by": "change"},
        ]

    ports.update_finding.side_effect = update
    ports.close_slow_followups.side_effect = close_slow
    ports.load_slow_tests.side_effect = load_slow
    assert subject.close_fixes(ports, pending.team, "change", "target") == ["f#1", "slow#2", "slow#4"]
    events = pending.events
    assert events[:3] == [
        "lock",
        ("read", True, {"change": ["slow#2", "f#1", "slow#4"], "other": ["f#3"]}),
        "unlock",
    ]
    update = ("update", False, "f#1", {"state": "closed", "fixed_by": "change", "closed": "the-time"})
    slow = ("slow", False, {"wo": "change", "slow_fixes": ["slow#2", "slow#4"]}, "the-time")
    read = ("read", True, {"change": ["slow#2", "f#1", "slow#4"], "other": ["f#3"]})
    save = ("save", True, {"other": ["f#3"]})
    assert events.index(update) < events.index(slow) < events.index("load")
    assert events.index(slow) < events.index(save)
    assert events.index(read, 2) < events.index(save)
    assert [event for event in events if event == read] == [read, read]
    ports.save_record.assert_called_once()


def test_ids_added_during_closure_remain_pending(ports, pending):
    pending.record = {"change": ["f#1"], "other": ["f#3"]}

    seen = []

    def update(team, fid, **fields):
        seen.append(json.loads(json.dumps(pending.record)))
        pending.record.setdefault("change", []).append("f#9")

    ports.update_finding.side_effect = update
    assert subject.close_fixes(ports, pending.team, "change", "target") == ["f#1"]
    assert seen == [{"change": ["f#1"], "other": ["f#3"]}]
    assert pending.record == {"change": ["f#9"], "other": ["f#3"]}


def test_entry_removed_concurrently_is_not_written(ports, pending):
    pending.record = {"change": ["f#1"], "other": ["f#3"]}

    def update(team, fid, **fields):
        pending.record.pop("change", None)

    ports.update_finding.side_effect = update
    assert subject.close_fixes(ports, pending.team, "change", "target") == ["f#1"]
    assert pending.record == {"other": ["f#3"]}
    ports.save_record.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'FindingsLock', 'close_slow_followups', 'find_finding', 'git', 'load_slow_tests', 'now', 'save_record', 'update_finding')
