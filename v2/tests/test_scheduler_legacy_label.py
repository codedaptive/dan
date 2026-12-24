# codechi:test zit
import unittest

import pytest

from dan.model.errors import HerdrError
from loop_support import ObservationFreshnessFixture


class LegacyLabelFixture(ObservationFreshnessFixture, unittest.TestCase):
    def legacy_labels(self, count):
        self.team.product = "dan-2x"
        seats = self.team.sessions()[:count]
        rows = [("Designer-Dan2x", "dan-2x-designer", "dan-2x-designer-dan2x"),
                ("Director-Dan2x", "dan-2x-director", "dan-2x-director-dan2x")]
        labels, names = {}, {}
        for seat, (key, agent, legacy) in zip(seats, rows):
            pane = f"p-{seat.key}"
            seat.key, seat.agent = key, agent
            labels[pane] = names[pane] = legacy
        pane_calls, agent_calls = [], []
        panes, agents = self.herdr.panes, self.herdr._agent_rows
        self.herdr.panes = lambda ws: [dict(p, label=labels.get(p["pane_id"], p["label"])) for p in panes(ws)]
        self.herdr._agent_rows = lambda: [dict(a, name=names.get(a["pane_id"], a["name"])) for a in agents()]
        def pane_rename(pane, name):
            pane_calls.append((pane, name))
            labels[pane] = name
        def agent_rename(pane, name):
            agent_calls.append((pane, name))
            names[pane] = name
        self.herdr.pane_rename = pane_rename
        self.herdr.agent_rename = agent_rename
        return seats, pane_calls, agent_calls


@pytest.fixture
def legacy_observation():
    fixture = LegacyLabelFixture()
    fixture.setUp()
    yield fixture
    fixture.doCleanups()


@pytest.mark.parametrize("count", [1, 2])
def test_observe_migrates_legacy_labels(legacy_observation, count):
    seats, pane_calls, agent_calls = legacy_observation.legacy_labels(count)
    result = legacy_observation.rt.observe("w1")
    expected = [(f"p-{pane}", seat.agent) for seat, pane in zip(seats, ("a", "b"))]
    for seat, (pane, _) in zip(seats, expected):
        assert result[seat.key][:2] == ("idle", pane)
    assert sorted(pane_calls) == sorted(expected)
    assert sorted(agent_calls) == sorted(expected)


def test_ensure_pane_reuses_legacy_label(legacy_observation):
    fixture = legacy_observation
    seats, pane_calls, _ = fixture.legacy_labels(1)
    created = []
    def tab_create(*args):
        created.append(("tab", args))
        return {"root_pane": {"pane_id": "new-pane"}}
    def pane_split(*args):
        created.append(("split", args))
        return {"pane": {"pane_id": "new-pane"}}
    fixture.herdr.tab_create = tab_create
    fixture.herdr.pane_split = pane_split
    assert fixture.rt.ensure_pane(seats[0], "w1") == "p-a"
    assert pane_calls == [("p-a", "dan-2x-designer")]
    assert created == []


def test_start_uses_legacy_pane_when_rename_fails(legacy_observation):
    fixture = legacy_observation
    seats, _, _ = fixture.legacy_labels(1)
    seat = seats[0]
    seat.kind = "staff"
    fixture.team.approve_dirs = lambda warn=None: 0
    def pane_rename(pane, name):
        raise HerdrError("rename_failed")
    fixture.herdr.pane_rename = pane_rename
    assert fixture.rt.start(seat, {}) is True
    assert len(fixture.herdr.runs) == 1
    pane, command = fixture.herdr.runs[0]
    assert pane == "p-a"
    assert command.startswith("bash ")
