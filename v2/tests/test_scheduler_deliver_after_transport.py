import pytest

from dan.fakes.panes import FakePanes
from dan.model.team import Session
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.scheduler import FakeStore
from loop_support import make_runtime


@pytest.mark.parametrize("status, expected", [
    pytest.param("blocked", "held", id="refused"),
    pytest.param("idle", "delivered", id="returns"),
])
def test_deliver_after_transport(tmp_path, team_inputs, status, expected):
    team = Team(*team_inputs(tmp_path))
    panes = FakePanes(loop.clock)
    pane = panes.workspace_create(str(tmp_path), "test")["root_pane"]["pane_id"]
    panes.attach_agent(pane, "a", status=status, pid=42, birth=1000)
    store = FakeStore()
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "hello")
    seen = []
    prompt = panes.agent_prompt

    def observe(target, text):
        seen.append(store.get(mid)["state"])
        return prompt(target, text)

    panes.agent_prompt = observe
    runtime = make_runtime(team, log=lambda _: None, herdr=panes, store=store)
    seat = Session("a", "Coord-a", "lane", "a", tmp_path)
    runtime.deliver(seat, mid, {"a": {"identity": {"pid": 42, "birth": 1000}}})

    assert seen == ["queued"]
    assert store.get(mid)["state"] == expected
