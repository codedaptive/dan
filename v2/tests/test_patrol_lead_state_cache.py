# codechi:test rit
"""Helper and lead state from real transcript records."""
import json

import pytest

from dan.testing.scheduler_read_log import ReadLog
from loop_support import record, write

NOW = 1_000_000.0


@pytest.mark.parametrize("case,expected", [
    ("new-name-absent", None),
    ("new-name-present", "helper2"),
    ("grown", "helper2"),
    ("shrunk", "helper2"),
    ("same-size", "helper2"),
    ("truncated-at-offset", "helper2"),
])
def test_lead_state_cached_prompts_and_offsets(patrol_inputs, tmp_path, case, expected):
    from dan.patrol.lead_state import lead_state
    from dan.policy.read_budget import ReadBudget

    ports = patrol_inputs(tmp_path)
    folder = tmp_path / "sid-a" / "subagents"
    ports.files.ensure_folder(folder)
    tree_a, tree_b = tmp_path / "wo" / "first", tmp_path / "wo" / "second"
    for ident in ("helper1", "helper2", "helper3"):
        text = f"Work in {tree_b}" if case == "new-name-present" and ident == "helper2" else "elsewhere " * 50
        meta = {"parentAgentId": "other"} if case == "truncated-at-offset" and ident != "helper2" else {}
        write(ports, folder, ident, [record("user", NOW - 600, text)], meta, NOW - 50)

    files = ReadLog(ports.files)
    rec = {"transcript": str(tmp_path / "sid-a.jsonl"), "starting_at": NOW - 100}
    reads = {ReadBudget.KEY: ReadBudget(512)} if case == "truncated-at-offset" else {}
    assert lead_state(files, rec, [tree_a], reads=reads) is None
    path = folder / "agent-helper2.jsonl"
    old_size = ports.files.info(path).size
    files.calls.clear()
    if case == "grown":
        ports.clock.wall_ns = int((NOW - 40) * 1e9)
        ports.files.append(path, json.dumps(record("user", NOW - 500, f"Work in {tree_a}")) + "\n")
    elif case == "shrunk":
        write(ports, folder, "helper2", [record("user", NOW - 500, f"Work in {tree_a}")], {}, NOW - 40)
    elif case == "same-size":
        text = f"Work in {tree_a}"
        write(ports, folder, "helper2", [record("user", NOW - 600, text + " " * (500 - len(text)))], {}, NOW - 40)
        assert ports.files.info(path).size == old_size
    elif case == "truncated-at-offset":
        assert old_size > 512
        assert reads[ReadBudget.KEY].left == 0
        line = json.dumps(record("user", NOW - 500, f"Work in {tree_a}"))
        ports.clock.wall_ns = int((NOW - 40) * 1e9)
        ports.files.write_text(path, line + " " * (511 - len(line.encode())) + "\n")
        assert ports.files.info(path).size == 512
        reads[ReadBudget.KEY].reset()
    found = lead_state(files, rec, [tree_b if case.startswith("new-name") else tree_a], reads=reads)
    helper_calls = [(path.name, method, offset) for path, method, offset in files.calls
                    if path.match("agent-*.jsonl")]
    if case.startswith("new-name"):
        assert not {name for name, _, _ in helper_calls} & {"agent-helper1.jsonl", "agent-helper3.jsonl"}
        if case == "new-name-absent":
            assert helper_calls == []
    else:
        assert [call[1:] for call in helper_calls if call[0] == "agent-helper2.jsonl"][:1] == [
            ("read_bytes", old_size if case == "grown" else 0)]
    assert (found["id"] if found is not None else None) == expected


def test_lead_state_rejudges_changed_metadata_and_start(patrol_inputs, tmp_path):
    from dan.patrol.lead_state import lead_state

    ports = patrol_inputs(tmp_path)
    folder = tmp_path / "sid-a" / "subagents"
    ports.files.ensure_folder(folder)
    tree = tmp_path / "wo" / "repair"
    write(ports, folder, "helper", [record("user", NOW - 600, f"Work in {tree}")], {}, NOW - 50)
    path = folder / "agent-helper.jsonl"

    files = ReadLog(ports.files)
    reads = {}
    rec = {"transcript": str(tmp_path / "sid-a.jsonl"), "starting_at": NOW - 100}
    assert lead_state(files, rec, [tree], reads=reads)["state"] == "quiet"
    ports.clock.wall_ns = int((NOW - 40) * 1e9)
    ports.files.write_text(folder / "agent-helper.meta.json", json.dumps({"finished": True}))
    files.paths.clear()
    assert lead_state(files, rec, [tree], reads=reads)["state"] == "dead"
    assert path in files.paths
    rec["starting_at"] = NOW - 30
    files.paths.clear()
    assert lead_state(files, rec, [tree], reads=reads)["state"] == "dead"
    assert path in files.paths


def test_lead_state_retries_unread_prompt_at_unchanged_signature(patrol_inputs, tmp_path):
    from dan.patrol.lead_state import lead_state
    from dan.policy.read_budget import ReadBudget

    ports = patrol_inputs(tmp_path)
    folder = tmp_path / "sid-a" / "subagents"
    ports.files.ensure_folder(folder)
    tree = tmp_path / "wo" / "repair"
    write(ports, folder, "helper", [record("user", NOW - 600, "x" * 1100),
                                    record("user", NOW - 500, f"Work in {tree}")], {}, NOW - 50)
    path = folder / "agent-helper.jsonl"

    class FailTwice:
        def __init__(self, files):
            self.files, self.offsets = files, []

        def __getattr__(self, name):
            return getattr(self.files, name)

        def read_bytes(self, name, *, offset=0, limit=None):
            if name == path:
                self.offsets.append(offset)
                if len(self.offsets) in (2, 3):
                    raise OSError("prompt unreadable")
            return self.files.read_bytes(name, offset=offset, limit=limit)

    files = FailTwice(ports.files)
    budget = ReadBudget(1024)
    reads = {ReadBudget.KEY: budget}
    rec = {"transcript": str(tmp_path / "sid-a.jsonl"), "starting_at": NOW - 100}
    info = ports.files.info(path)
    signature = (info.size, info.mtime_ns)
    for _ in range(3):
        assert lead_state(files, rec, [tree], reads=reads) is None
        budget.reset()
    assert files.offsets == [0, 1024, 1024]
    info = ports.files.info(path)
    assert (info.size, info.mtime_ns) == signature
    found = lead_state(files, rec, [tree], reads=reads)
    assert found is not None
    assert found["id"] == "helper"
    assert files.offsets[3] == 1024


def test_lead_state_retries_unread_tail_next_round(patrol_inputs, tmp_path):
    from dan.patrol.lead_state import lead_state
    from dan.policy.read_budget import ReadBudget

    ports = patrol_inputs(tmp_path)
    folder = tmp_path / "sid-a" / "subagents"
    ports.files.ensure_folder(folder)
    tree = tmp_path / "wo" / "repair"
    write(ports, folder, "helper", [record("user", NOW - 600, f"Work in {tree}")], {}, NOW - 50)
    path = folder / "agent-helper.jsonl"

    class FailTail:
        def __init__(self, files):
            self.files, self.calls = files, 0

        def __getattr__(self, name):
            return getattr(self.files, name)

        def read_bytes(self, name, **kwargs):
            if name == path:
                self.calls += 1
                if self.calls in (2, 3):
                    raise OSError("tail unreadable")
            return self.files.read_bytes(name, **kwargs)

    files = FailTail(ports.files)
    budget = ReadBudget(10000)
    reads = {ReadBudget.KEY: budget}
    rec = {"transcript": str(tmp_path / "sid-a.jsonl"), "starting_at": NOW - 100}
    assert lead_state(files, rec, [tree], reads=reads) is None
    budget.reset()
    unread = lead_state(files, rec, [tree], reads=reads)
    assert unread["state"] == "quiet"
    budget.reset()
    before = files.calls
    found = lead_state(files, rec, [tree], reads=reads)
    assert files.calls == before + 1
    assert found["state"] == "quiet"
    assert found["last_at"] == NOW - 600
    assert not found.get("unread")


def test_lead_state_large_transcript_carries_across_budget_resets(patrol_inputs, tmp_path, monkeypatch):
    from dan.patrol.lead_state import lead_state
    from dan.policy.read_budget import ReadBudget

    monkeypatch.setattr("dan.team._helper_end.TAIL", 300)
    ports = patrol_inputs(tmp_path)
    folder = tmp_path / "sid-a" / "subagents"
    ports.files.ensure_folder(folder)
    tree = tmp_path / "wo" / "repair"
    rows = [record("user", NOW - 600, "x" * 760) for _ in range(4)]
    rows.append(record("user", NOW - 500, f"Work in {tree}"))
    write(ports, folder, "helper", rows, {}, NOW - 50)

    files = ReadLog(ports.files)
    budget = ReadBudget(1000)
    reads = {ReadBudget.KEY: budget}
    rec = {"transcript": str(tmp_path / "sid-a.jsonl"), "starting_at": NOW - 100}
    found = lead_state(files, rec, [tree], reads=reads)
    assert 0 < sum(files.sizes) <= 1000
    assert found is None
    for _ in range(8):
        budget.reset()
        files.calls.clear()
        files.sizes.clear()
        found = lead_state(files, rec, [tree], reads=reads)
        assert sum(files.sizes) <= budget.limit + 300
        if found is not None:
            break
    assert found is not None and found["id"] == "helper"
    budget.reset()
    files.calls.clear()
    files.sizes.clear()
    found = lead_state(files, rec, [tree], reads=reads)
    assert sum(files.sizes) <= budget.limit + 300
    assert found is not None and found["id"] == "helper"
    assert files.calls == []
