# codechi:test rit
"""A new patrol sees both departures and arrivals after the previous occupancy sample."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.mailstore import FakeMailStore
from dan.patrol.findings import findings
from dan.testing.patrol import wait_evidence


@pytest.fixture
def patrol_team():
    now = 1_800_000_000
    tree = Path("/team/B")
    records = [{"wo": name, "zone": "z", "tree": str(tree)} for name in ("A", "B")]
    ports, session = wait_evidence(records, {"z": "A · waits for B · -"}, [], now, now - 5 * 3600)
    import json
    for row in records:
        ports.files.write_text(session.root / "land/wo" / (row["wo"] + ".json"), json.dumps(row))
    team = SimpleNamespace(t=session, dir=session.root, manifest=session.root / "team.toml",
                           team_json=lambda: {"lanes": {"z": {}}}, held=lambda lane: False,
                           halted=lambda: False)
    return ports, team, FakeMailStore(ports.clock), tree, now


def test_patrol_fresh_leads_reports_after_lead_leaves(patrol_team):
    ports, team, store, tree, now = patrol_team
    ports.ledger.occupied.add(tree)
    first = findings(ports, team, {}, {}, store, now)
    assert not any("STALLED WAIT on B" in line for line in first), first
    ports.ledger.occupied.clear()
    second = findings(ports, team, {}, {}, store, now)
    assert any("STALLED WAIT on B" in line for line in second), second


def test_patrol_fresh_leads_clears_after_lead_arrives(patrol_team):
    ports, team, store, tree, now = patrol_team
    first = findings(ports, team, {}, {}, store, now)
    assert any("STALLED WAIT on B" in line for line in first), first
    ports.ledger.occupied.add(tree)
    second = findings(ports, team, {}, {}, store, now)
    assert not any("STALLED WAIT on B" in line for line in second), second
