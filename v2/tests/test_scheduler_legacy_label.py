# codechi:test zit
import unittest
from unittest.mock import Mock

import pytest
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


@pytest.mark.parametrize("operation", ["ensure_pane", "observe"])
def test_legacy_label_is_not_adopted(legacy_observation, operation):
    fixture = legacy_observation
    seats, pane_calls, agent_calls = fixture.legacy_labels(1)
    seat = seats[0]
    seat.kind = "lane"
    fixture.herdr.tab_create = Mock(return_value={"root_pane": {"pane_id": "new-pane"}})
    fixture.herdr.pane_split = Mock(return_value={"pane": {"pane_id": "new-pane"}})
    if operation == "ensure_pane":
        assert fixture.rt.ensure_pane(seat, "w1") == "new-pane"
        fixture.herdr.tab_create.assert_called_once()
    else:
        assert fixture.rt.observe("w1")[seat.key] == ("absent", None, None)
        fixture.herdr.tab_create.assert_not_called()
        fixture.herdr.pane_split.assert_not_called()
        assert pane_calls == []
        assert agent_calls == []
    assert all(pane != "p-a" for pane, _ in pane_calls)
    assert all(pane != "p-a" for pane, _ in agent_calls)
