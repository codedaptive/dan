# codechi:test rit
import json
from datetime import UTC
from types import SimpleNamespace

import pytest
from dan.fakes.mailstore import FakeMailStore
from dan.patrol import findings as patrol
from dan.testing.patrol import patrol_inputs

NOW = 2_000_000_000.0


@pytest.mark.parametrize("limit,discarded", [(1, True), (10000, False)], ids=["deferred", "room"])
def test_findings_discards_a_deferred_round(tmp_path, limit, discarded):
    from dan.policy.read_budget import ReadBudget

    root = tmp_path / "team"
    team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                           manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                           held=lambda key: False)
    ports = patrol_inputs(root, now=NOW)
    tree = root / "wo" / "alpha" / "repair"
    ports.files.ensure_folder(tree)
    ports.ledger.rows["alpha"] = [["repair", "working", "repair"]]
    ports.ledger.paths["alpha", "repair"] = tree
    orders = root / "land" / "wo"
    ports.files.ensure_folder(orders)
    ports.files.write_text(orders / "parked.json", json.dumps({
        "wo": "parked", "zone": "alpha", "tree": str(root / "wo" / "alpha" / "parked"),
        "held": {"at": "2026-12-01T00:00:00Z", "because": "waiting"}}))
    session = root / "session.jsonl"
    folder = session.with_suffix("") / "subagents"
    ports.files.ensure_folder(folder)
    ports.files.write_text(folder / "agent-helper.jsonl", json.dumps({
        "type": "user", "message": {"content": "Work elsewhere"}}) + "\n")
    budget = ReadBudget(limit)
    assert budget.take(1)
    reads = {ReadBudget.KEY: budget}
    if discarded:
        with ReadBudget.judgment(reads):
            assert budget.take(1)
    store = FakeMailStore(ports.clock, zone=UTC)

    lines = patrol.findings(ports, team, {"alpha": "working"},
                            {"alpha": {"transcript": str(session)}}, store, NOW, reads=reads)
    assert ports.files.exists(root / "parked.json") is (not discarded)
    assert (lines is None) is discarded
    assert (ReadBudget.deferred(reads) > 0) is discarded
    if not discarded:
        assert any("LEAD NOT FOUND" in line for line in lines)


def test_findings_carries_lead_states_across_budget_resets(tmp_path):
    from dataclasses import replace
    from dan.policy.read_budget import ReadBudget

    root = tmp_path / "team"
    team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                           manifest="fake.toml", team_json=lambda: {"lanes": {}}, held=lambda key: False)
    ports = patrol_inputs(root, now=NOW)
    orders = root / "land" / "wo"
    ports.files.ensure_folder(orders)
    paths, state = [], {}
    for lane in ("alpha", "beta", "gamma", "delta"):
        tree = root / "wo" / lane / "repair"
        ports.files.ensure_folder(tree)
        ports.files.write_text(orders / f"{lane}.json", json.dumps({
            "wo": f"repair-{lane}", "zone": lane, "tree": str(tree)}))
        session = root / f"{lane}.jsonl"
        folder = session.with_suffix("") / "subagents"
        ports.files.ensure_folder(folder)
        path = folder / "agent-lead.jsonl"
        ports.files.write_text(path, json.dumps({
            "type": "user", "timestamp": "2020-01-01T00:00:00Z",
            "message": {"content": f"Work in {tree} " + "x" * 400}}) + "\n")
        paths.append(path)
        state[lane] = {"transcript": str(session)}

    class ReadStarts:
        def __init__(self, files):
            self.files, self.starts = files, []

        def __getattr__(self, name):
            return getattr(self.files, name)

        def read_bytes(self, path, *, offset=0, limit=None):
            data = self.files.read_bytes(path, offset=offset, limit=limit)
            if path in paths and offset == 0:
                self.starts.append(path)
            return data

    files = ReadStarts(ports.files)
    ports = replace(ports, files=files)
    budget = ReadBudget(1000)
    reads = {ReadBudget.KEY: budget}
    store = FakeMailStore(ports.clock, zone=UTC)
    deferred = False
    for _ in range(8):
        lines = patrol.findings(ports, team, {}, state, store, NOW, reads=reads)
        assert all(files.starts.count(path) <= 2 for path in paths)
        if lines is not None:
            break
        deferred = True
        budget.reset()
    assert deferred
    assert lines is not None
    assert [files.starts.count(path) for path in paths] == [2, 2, 2, 2]
    assert {line for line in lines if "OLD LEAD" in line} == {
        "alpha: OLD LEAD on repair-alpha, started over 4 h ago",
        "beta: OLD LEAD on repair-beta, started over 4 h ago",
        "gamma: OLD LEAD on repair-gamma, started over 4 h ago",
        "delta: OLD LEAD on repair-delta, started over 4 h ago",
    }


def test_findings_finds_first_prompt_after_failed_growth_read(tmp_path):
    from dataclasses import replace
    from dan.policy.read_budget import ReadBudget

    root = tmp_path / "team"
    team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                           manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                           held=lambda key: False)
    ports = patrol_inputs(root, now=NOW)
    tree = root / "wo" / "alpha" / "repair"
    ports.files.ensure_folder(tree)
    ports.ledger.rows["alpha"] = [["repair", "working", "repair"]]
    ports.ledger.paths["alpha", "repair"] = tree
    session = root / "session.jsonl"
    folder = session.with_suffix("") / "subagents"
    ports.files.ensure_folder(folder)
    path = folder / "agent-lead.jsonl"
    ports.files.write_text(path, json.dumps({"type": "user", "timestamp": "2020-01-01T00:00:00Z",
                                            "message": {"content": f"Work in {tree}"}}) + "\n")

    class FailTwice:
        def __init__(self, files):
            self.files, self.remaining = files, 0

        def __getattr__(self, name):
            return getattr(self.files, name)

        def read_bytes(self, name, **kwargs):
            if name == path and self.remaining:
                self.remaining -= 1
                raise OSError("prompt unreadable")
            return self.files.read_bytes(name, **kwargs)

    files = FailTwice(ports.files)
    ports = replace(ports, files=files)
    budget = ReadBudget(10000)
    reads = {ReadBudget.KEY: budget}
    store = FakeMailStore(ports.clock, zone=UTC)
    state = {"alpha": {"transcript": str(session)}}
    status = {"alpha": "working"}
    assert patrol.findings(ports, team, status, state, store, NOW, reads=reads) is not None
    ports.files.append(path, json.dumps({"type": "api-request"}) + "\n")
    files.remaining = 2
    budget.reset()
    assert patrol.findings(ports, team, status, state, store, NOW, reads=reads) is None
    budget.reset()
    assert patrol.findings(ports, team, status, state, store, NOW, reads=reads) is not None
    assert files.remaining == 0
    ports.files.append(path, json.dumps({"type": "api-request"}) + "\n")
    budget.reset()
    lines = patrol.findings(ports, team, status, state, store, NOW, reads=reads)
    assert lines is not None
    assert not any("LEAD NOT FOUND" in line for line in lines)
    assert any("alpha: QUIET LEAD on repair: helper lead" in line for line in lines)


@pytest.mark.parametrize("failed_read,permanent", [
    pytest.param("prompt", False, id="prompt-once"),
    pytest.param("tail", False, id="tail-once"),
    pytest.param("prompt", True, id="prompt-unreadable"),
    pytest.param("tail", True, id="tail-unreadable"),
    pytest.param("prompt-then-tail", False, id="independent-read-kinds"),
])
def test_findings_defers_failed_lead_read(tmp_path, failed_read, permanent):
    from dataclasses import replace
    from dan.policy.read_budget import ReadBudget

    root = tmp_path / "team"
    team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                           manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                           held=lambda key: False)
    ports = patrol_inputs(root, now=NOW)
    tree = root / "wo" / "alpha" / "repair"
    ports.files.ensure_folder(tree)
    ports.ledger.rows["alpha"] = [["repair", "working", "repair"]]
    ports.ledger.paths["alpha", "repair"] = tree
    session = root / "session.jsonl"
    folder = session.with_suffix("") / "subagents"
    ports.files.ensure_folder(folder)
    path = folder / "agent-lead.jsonl"
    ports.files.write_text(path, json.dumps({"type": "user", "timestamp": "2020-01-01T00:00:00Z",
                                            "message": {"content": f"Work in {tree}"}}) + "\n")
    size = ports.files.info(path).size

    class FailOnce:
        def __init__(self, files):
            self.files, self.failed, self.calls = files, False, 0

        def __getattr__(self, name):
            return getattr(self.files, name)

        def read_bytes(self, name, *, offset=0, limit=None):
            if name == path:
                self.calls += 1
                fail = (self.calls in (1, 3) if failed_read == "prompt-then-tail" else
                        (not self.failed or permanent) and self.calls >= (1 if failed_read == "prompt" else 2))
                if fail:
                    self.failed = True
                    raise OSError("transcript unreadable")
            return self.files.read_bytes(name, offset=offset, limit=limit)

    files = FailOnce(ports.files)
    ports = replace(ports, files=files)
    budget = ReadBudget(10000)
    reads = {ReadBudget.KEY: budget}
    store = FakeMailStore(ports.clock, zone=UTC)
    state = {"alpha": {"transcript": str(session)}}
    assert patrol.findings(ports, team, {"alpha": "working"}, state, store, NOW, reads=reads) is None
    assert files.failed
    budget.reset()
    lines = patrol.findings(ports, team, {"alpha": "working"}, state, store, NOW, reads=reads)
    if failed_read == "prompt-then-tail":
        assert lines is None
        budget.reset()
        lines = patrol.findings(ports, team, {"alpha": "working"}, state, store, NOW, reads=reads)
    assert lines is not None
    if permanent and failed_read == "prompt":
        assert any("alpha: LEAD NOT FOUND on repair" in line for line in lines)
    else:
        assert any("alpha: QUIET LEAD on repair: helper lead" in line for line in lines)
        assert not any("LEAD NOT FOUND" in line for line in lines)
    if not permanent:
        assert 10000 - budget.left == size * (2 if failed_read == "prompt" else 1)
    else:
        for _ in range(2):
            budget.reset()
            assert patrol.findings(ports, team, {"alpha": "working"}, state, store, NOW, reads=reads) is not None
