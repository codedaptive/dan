# codechi:test rit
import json

import pytest

from dan.policy.read_budget import ReadBudget
from dan.scheduler._dead_helpers import _dead_helpers
from dan.testing import scheduler as loop
from test_scheduler_api_transcript import REQUEST


@pytest.mark.parametrize("passes", [
    [(1799, "unknown", [], False, True)],
    [(1799, "unknown", [], False, True), (1800, "unknown", ["a"], True, True),
     (1801, "unknown", [], True, True)],
    [(1800, "unknown", ["a"], True, True), (1801, "readable", [], True, True)],
    [(1799, "readable", ["a"], True, False), (1800, "readable", [], True, False)],
    [(1799, "stopped", [], True, False), (1800, "stopped", [], True, False)],
], ids=["under-bound", "at-bound-once", "at-bound-then-readable", "readable-not-stopped", "readable-stopped"])
def test_dead_helpers_unknown_stop_bound(tmp_path, passes):
    class UnreadableSession:
        def __init__(self):
            self.broken = True

        def __getattr__(self, name):
            return getattr(loop.files, name)

        def read_bytes(self, path, **kwargs):
            if path == other or (path == transcript and self.broken):
                raise OSError("unreadable transcript")
            return loop.files.read_bytes(path, **kwargs)

    transcript = tmp_path / "session.jsonl"
    helper = tmp_path / "session" / "subagents" / "agent-a.jsonl"
    other = helper.with_name("agent-b.jsonl")
    loop.write(transcript, json.dumps({"type": "user", "message": {"content": "go"}}) + "\n")
    loop.write(helper, json.dumps(REQUEST) + "\n")
    loop.write(helper.with_suffix(".meta.json"), json.dumps({"finished": True}))
    files, rec, budget = UnreadableSession(), {}, ReadBudget(10_000)
    reads, first = {ReadBudget.KEY: budget}, 1_000_000
    assert _dead_helpers(files, rec, transcript, now=first, reads=reads) == []
    budget.reset()
    assert _dead_helpers(files, rec, transcript, now=first, reads=reads) == []
    assert rec["helpers"]["a"]["unknown_at"] == first
    assert not rec["helpers"]["a"].get("dead_named")
    loop.write(other, json.dumps(REQUEST) + "\n")
    before = budget.deferrals
    for offset, state, expected, named, retains_unknown in passes:
        budget.reset()
        if state != "unknown" and files.broken:
            if state == "stopped":
                stop = {"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "stop1", "name": "TaskStop", "input": {"task_id": "a"}}]}}
                loop.write(transcript, json.dumps(stop) + "\n")
            files.broken = False
        found = _dead_helpers(files, rec, transcript, now=first + offset, reads=reads)
        assert [h["id"] for h in found] == expected
        entry = rec["helpers"]["a"]
        assert bool(entry.get("dead_named")) is named
        if retains_unknown:
            assert entry["unknown_at"] == first
        else:
            assert "unknown_at" not in entry
        if expected:
            assert bool(found[0].get("unknown_stop")) is (state == "unknown")
            if state == "unknown":
                assert entry["unknown_sent"] is True
    assert budget.deferrals > before
