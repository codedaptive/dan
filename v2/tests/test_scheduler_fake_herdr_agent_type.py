import pytest

from dan.fakes.clock import FakeClock
from dan.model.errors import HerdrError
from dan.scheduler.codex_pane_transport import CodexPaneTransport
from dan.testing.scheduler_panes import FakeHerdr


@pytest.mark.parametrize(
    "target,text,refuse,expected_typed,expected_screen,expected_code",
    [
        pytest.param("writer", "hello", None, [("writer", "hello")], "hello", None, id="sent"),
        pytest.param("p-writer", "x", None, [("p-writer", "x")], "x", None, id="sent-by-pane"),
        pytest.param("writer", "hello", "agent_blocked", [], None, "agent_blocked", id="refused"),
        pytest.param("ghost", "hello", None, [], None, "agent_not_found", id="unknown-target"),
    ],
)
def test_fake_herdr_agent_type(target, text, refuse, expected_typed, expected_screen, expected_code):
    herdr = FakeHerdr({"writer": "idle"})
    herdr.refuse = refuse
    if expected_code is None:
        assert herdr.agent_type(target, text) == "p-writer"
    else:
        with pytest.raises(HerdrError) as failure:
            herdr.agent_type(target, text)
        assert failure.value.code == expected_code
    assert herdr.typed == expected_typed
    assert herdr.agent_screen(target) == expected_screen


@pytest.mark.parametrize("agent,text,pane", [
    pytest.param("writer", "hello", "p-writer", id="enter-on-typed-pane"),
])
def test_codex_pane_transport_deliver(agent, text, pane):
    herdr = FakeHerdr({agent: "idle"})
    clock = FakeClock()
    before_enter = []
    clock.call_later(0.5, lambda: before_enter.append((list(herdr.typed), list(herdr.keys))))
    CodexPaneTransport(herdr, clock).deliver(agent, text)
    assert before_enter == [([("writer", "hello")], [])]
    assert herdr.keys == [(pane, "enter")]
    assert herdr.key_groups == ["pane"]
    assert clock.monotonic() == 1


def test_fake_herdr_agent_type_one_line():
    herdr = FakeHerdr({"writer": "idle"})
    herdr.screen = "> "
    herdr.agent_type("p-writer", "typed")
    herdr.agent_type("writer", " on")
    assert herdr.agent_screen("writer") == "> typed on"
