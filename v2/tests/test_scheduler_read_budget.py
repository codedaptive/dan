# codechi:test rit
import json

import pytest

from dan.policy.read_budget import ReadBudget
from dan.scheduler._dead_helpers import _dead_helpers
from dan.scheduler.waiting_helpers import waiting_helpers
from dan.testing import scheduler as loop
from test_scheduler_api_transcript import ANSWER, REQUEST


def test_waiting_helpers_retries_failed_read(tmp_path):
    class FailsOnce:
        def __init__(self):
            self.failed = False

        def __getattr__(self, name):
            return getattr(loop.files, name)

        def read_bytes(self, path, **kwargs):
            if path == helper and not self.failed:
                self.failed = True
                raise OSError("temporary read failure")
            return loop.files.read_bytes(path, **kwargs)

    transcript = tmp_path / "session.jsonl"
    helper = tmp_path / "session" / "subagents" / "agent-a.jsonl"
    loop.write(helper, json.dumps(REQUEST) + "\n")
    files, reads = FailsOnce(), {}
    assert waiting_helpers(files, transcript, None, 1796206600, reads=reads) == []
    assert [h["id"] for h in waiting_helpers(files, transcript, None, 1796206600, reads=reads)] == ["a"]


def test_dead_helpers_reads_session_once_per_pass(tmp_path):
    class RecordingFiles:
        def __init__(self):
            self.session_reads = 0

        def __getattr__(self, name):
            return getattr(loop.files, name)

        def read_bytes(self, path, **kwargs):
            if path == transcript:
                self.session_reads += 1
            return loop.files.read_bytes(path, **kwargs)

    transcript = tmp_path / "session.jsonl"
    loop.write(transcript, json.dumps({"type": "user", "message": {"content": "go"}}) + "\n")
    subagents = tmp_path / "session" / "subagents"
    for agent in "abc":
        loop.write(subagents / f"agent-{agent}.jsonl", json.dumps(REQUEST) + "\n")
        loop.write(subagents / f"agent-{agent}.meta.json", json.dumps({"finished": True}))
    files = RecordingFiles()
    found = _dead_helpers(files, {}, transcript, now=0)
    assert [h["id"] for h in found] == ["a", "b", "c"]
    assert files.session_reads == 2


def test_dead_helpers_retries_failed_read(tmp_path):
    class FailsOnce:
        def __init__(self):
            self.failed = False

        def __getattr__(self, name):
            return getattr(loop.files, name)

        def read_bytes(self, path, **kwargs):
            if path == helper and not self.failed:
                self.failed = True
                raise OSError("temporary read failure")
            return loop.files.read_bytes(path, **kwargs)

    transcript = tmp_path / "session.jsonl"
    loop.write(transcript, json.dumps({"type": "user", "message": {"content": "go"}}) + "\n")
    helper = tmp_path / "session" / "subagents" / "agent-a.jsonl"
    loop.write(helper, json.dumps(ANSWER) + "\n")
    loop.write(helper.with_suffix(".meta.json"), json.dumps({"finished": True}))
    files, rec, reads = FailsOnce(), {}, {}
    assert _dead_helpers(files, rec, transcript, now=0, reads=reads) == []
    assert "a" not in rec["helpers"]
    assert _dead_helpers(files, rec, transcript, now=0, reads=reads) == []
    assert rec["helpers"]["a"]["state"] == "handed back"
    assert not rec["helpers"]["a"].get("dead_named")


@pytest.mark.parametrize("finished,source,state", [(False, "helper", "quiet"), (True, "helper", "quiet")],
                         ids=["no-meta", "finished"])
def test_dead_helpers_judges_repeated_failed_read(tmp_path, finished, source, state):
    class UnreadableFiles:
        def __getattr__(self, name):
            return getattr(loop.files, name)

        def read_bytes(self, path, **kwargs):
            if path == helper:
                raise OSError("persistent read failure")
            return loop.files.read_bytes(path, **kwargs)

    transcript = tmp_path / "session.jsonl"
    loop.write(transcript, json.dumps({"type": "user", "message": {"content": "go"}}) + "\n")
    helper = tmp_path / "session" / "subagents" / "agent-a.jsonl"
    loop.write(helper, json.dumps(ANSWER) + "\n")
    if finished:
        loop.write(helper.with_suffix(".meta.json"), json.dumps({"finished": True}))
    budget = ReadBudget(10_000)
    files, rec, reads = UnreadableFiles(), {}, {ReadBudget.KEY: budget}
    assert _dead_helpers(files, rec, transcript, now=0, reads=reads) == []
    assert "a" not in rec["helpers"]
    budget.reset()
    assert _dead_helpers(files, rec, transcript, now=0, reads=reads) == []
    assert rec["helpers"]["a"]["state"] == state
    assert not rec["helpers"]["a"].get("dead_named")


@pytest.mark.parametrize("end", ["closed", "interrupted", "previous-start"])
def test_dead_helpers_waits_for_unreadable_taskstop_source(tmp_path, end):
    class UnreadableSession:
        def __init__(self):
            self.broken = True

        def __getattr__(self, name):
            return getattr(loop.files, name)

        def read_bytes(self, path, **kwargs):
            if path == transcript and self.broken:
                raise OSError("persistent read failure")
            return loop.files.read_bytes(path, **kwargs)

    transcript = tmp_path / "session.jsonl"
    loop.write(transcript, json.dumps({"type": "user", "message": {"content": "go"}}) + "\n")
    helper = tmp_path / "session" / "subagents" / "agent-a.jsonl"
    last = {"type": "user", "timestamp": "2026-12-02T10:00:00.000Z",
            "message": {"content": "[Request interrupted by user]"}} if end == "interrupted" else REQUEST
    loop.write(helper, json.dumps(last) + "\n")
    if end == "closed":
        loop.write(helper.with_suffix(".meta.json"), json.dumps({"finished": True}))
    rec = {"starting_at": loop.files.info(helper).mtime + 10} if end == "previous-start" else {}
    budget = ReadBudget(10_000)
    files, reads = UnreadableSession(), {ReadBudget.KEY: budget}
    for turn in range(2):
        assert _dead_helpers(files, rec, transcript, now=0, reads=reads) == []
        if turn == 0:
            assert "a" not in rec["helpers"]
        else:
            assert not rec["helpers"]["a"].get("dead_named")
            assert rec["helpers"]["a"]["unknown_at"] == 0
        budget.reset()
    files.broken = False
    assert [h["id"] for h in _dead_helpers(files, rec, transcript, now=0, reads=reads)] == ["a"]
    assert rec["helpers"]["a"]["state"] == "dead"
    assert rec["helpers"]["a"]["dead_named"]


def test_dead_helpers_offers_unknown_stop_again_after_deferring_pass(tmp_path):
    class Unreadable:
        def __init__(self):
            self.session_broken = True

        def __getattr__(self, name):
            return getattr(loop.files, name)

        def read_bytes(self, path, **kwargs):
            if path == other or (path == transcript and self.session_broken):
                raise OSError("persistent read failure")
            return loop.files.read_bytes(path, **kwargs)

    transcript = tmp_path / "session.jsonl"
    loop.write(transcript, json.dumps({"type": "user", "message": {"content": "go"}}) + "\n")
    subagents = tmp_path / "session" / "subagents"
    helper, other = subagents / "agent-a.jsonl", subagents / "agent-b.jsonl"
    loop.write(helper, json.dumps(REQUEST) + "\n")
    loop.write(helper.with_suffix(".meta.json"), json.dumps({"finished": True}))
    budget = ReadBudget(10_000)
    files, rec, reads = Unreadable(), {}, {ReadBudget.KEY: budget}
    for turn in range(2):
        loop.write(other, json.dumps(REQUEST) + "\n" * (turn + 1))
        assert _dead_helpers(files, rec, transcript, now=0, reads=reads) == []
        if turn == 0:
            assert "a" not in rec["helpers"]
        else:
            assert not rec["helpers"]["a"].get("dead_named")
            assert rec["helpers"]["a"]["unknown_at"] == 0
        budget.reset()
    files.session_broken = False
    loop.write(other, json.dumps(REQUEST) + "\n" * 3)
    assert [h["id"] for h in _dead_helpers(files, rec, transcript, now=0, reads=reads)] == ["a"]


def test_dead_helpers_budget_carries_child_reads(tmp_path):
    class RecordingFiles:
        def __init__(self):
            self.opened = []

        def __getattr__(self, name):
            return getattr(loop.files, name)

        def read_bytes(self, path, **kwargs):
            data = loop.files.read_bytes(path, **kwargs)
            if path.parent == subagents and path.suffix == ".jsonl":
                self.opened.append((path.stem.removeprefix("agent-"), len(data)))
            return data

    transcript = tmp_path / "session.jsonl"
    session_text = json.dumps({"type": "user", "message": {"content": "go"}}) + "\n"
    loop.write(transcript, session_text)
    subagents = tmp_path / "session" / "subagents"
    dead_text = json.dumps({**REQUEST, "padding": "x" * 150}) + "\n"
    for agent in "abc":
        loop.write(subagents / f"agent-{agent}.jsonl", dead_text)
        loop.write(subagents / f"agent-{agent}.meta.json", json.dumps({"finished": True}))
    parent = {"type": "assistant", "timestamp": "2026-12-02T10:00:00.000Z", "message": {"content": [
        {"type": "tool_use", "id": "toolu_1", "name": "Agent", "input": {"description": "child"}}]}}
    parent_text = json.dumps(parent) + "\n"
    child_text = json.dumps({**ANSWER, "padding": "x" * 250}) + "\n"
    loop.write(subagents / "agent-p.jsonl", parent_text)
    child = subagents / "agent-k.jsonl"
    loop.write(child, child_text)
    loop.write(subagents / "agent-k.meta.json", json.dumps({"parentAgentId": "p", "toolUseId": "toolu_1",
                                                           "finished": True}))
    largest_tail = max(len(text.encode()) for text in (session_text, dead_text, parent_text, child_text))
    files = RecordingFiles()
    rec = {"helpers": {"k": {"state": "handed back", "mtime": loop.files.info(child).mtime}}}
    budget = ReadBudget(500)
    reads = {ReadBudget.KEY: budget}
    reported, all_reads, parent_judged = [], [], False
    for turn in range(8):
        files.opened.clear()
        found = _dead_helpers(files, rec, transcript, now=0, reads=reads)
        ids = [h["id"] for h in found]
        assert sum(size for _, size in files.opened) <= 500 + largest_tail
        all_reads.extend(agent for agent, _ in files.opened)
        for agent in set("abc") - set(reported) - set(ids):
            assert not rec["helpers"].get(agent, {}).get("dead_named")
        if turn == 0:
            assert set("abcp") - set(rec["helpers"])
        parent_judged = rec["helpers"].get("p", {}).get("state") == "blocked" or parent_judged
        reported.extend(ids)
        budget.reset()
        if len(reported) == 3 and parent_judged:
            break
    assert sorted(reported) == ["a", "b", "c"]
    assert parent_judged
    assert set(all_reads) == {"a", "b", "c", "k", "p"}
    assert len(all_reads) == len(set(all_reads))
