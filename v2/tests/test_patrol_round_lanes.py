# codechi:test rit
from datetime import UTC
from types import SimpleNamespace

from dan.fakes.mailstore import FakeMailStore
from dan.patrol import findings as patrol
from dan.testing.patrol import patrol_inputs

NOW = 2_000_000_000.0


def test_findings_carries_judged_lanes_across_budget_resets(tmp_path):
    from dataclasses import replace
    from dan.policy.read_budget import ReadBudget

    root = tmp_path / "team"
    team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                           manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}, "beta": {}, "gamma": {}}},
                           held=lambda key: False)
    ports = patrol_inputs(root, now=NOW)

    class LedgerLog:
        def __init__(self, ledger):
            self.ledger, self.lanes = ledger, []

        def __getattr__(self, name):
            return getattr(self.ledger, name)

        def lane_states(self, team, lane, record, now, transcript):
            self.lanes.append(lane)
            return self.ledger.lane_states(team, lane, record, now, transcript)

    ledger = LedgerLog(ports.ledger)
    ports = replace(ports, ledger=ledger)
    store = FakeMailStore(ports.clock, zone=UTC)
    state = {}
    for lane in ("alpha", "beta", "gamma"):
        session = root / f"{lane}.jsonl"
        folder = session.with_suffix("") / "subagents"
        ports.files.ensure_folder(folder)
        ports.files.write_text(folder / "agent-helper.jsonl", "x" * 600)
        state[lane] = {"transcript": str(session)}
    alpha = store.add("team", "sender", "NOTE", "alpha", "alpha", "waiting")
    store.add("team", "sender", "NOTE", "beta", "beta", "waiting")
    store.add("team", "sender", "NOTE", "gamma", "gamma", "waiting")
    budget = ReadBudget(1000)
    reads = {ReadBudget.KEY: budget}

    first = patrol.findings(ports, team, {}, state, store, NOW + 7200, reads=reads)
    assert first is None
    assert 1000 - budget.left <= 2000
    assert ledger.lanes == ["alpha", "beta"]
    store.drop([alpha], "delivered between rounds")
    budget.reset()
    ledger.lanes.clear()
    second = patrol.findings(ports, team, {}, state, store, NOW + 7200, reads=reads)
    assert 1000 - budget.left <= 2000
    assert ledger.lanes == ["alpha", "gamma"]
    assert second is not None
    assert not any(line.startswith("alpha: ABSENT WITH MAIL") for line in second)
    assert any(line.startswith("beta: ABSENT WITH MAIL") for line in second)
    assert any(line.startswith("gamma: ABSENT WITH MAIL") for line in second)


def test_findings_unchanged_lanes_finish_in_one_tick(tmp_path):
    from dan.policy.read_budget import ReadBudget

    root = tmp_path / "team"
    team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                           manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}, "beta": {}, "gamma": {}}},
                           held=lambda key: False)
    ports = patrol_inputs(root, now=NOW)
    store = FakeMailStore(ports.clock, zone=UTC)
    state = {}
    for lane in ("alpha", "beta", "gamma"):
        session = root / f"{lane}.jsonl"
        folder = session.with_suffix("") / "subagents"
        ports.files.ensure_folder(folder)
        ports.files.write_text(folder / "agent-helper.jsonl", "x" * 600)
        state[lane] = {"transcript": str(session)}
    budget = ReadBudget(100)
    reads = {ReadBudget.KEY: budget}
    for _ in range(8):
        lines = patrol.findings(ports, team, {}, state, store, NOW, reads=reads)
        if lines is not None:
            break
        budget.reset()
    assert isinstance(lines, list)
    budget.reset()
    lines = patrol.findings(ports, team, {}, state, store, NOW, reads=reads)
    assert isinstance(lines, list)
    assert budget.left == 100
