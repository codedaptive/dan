# codechi:test zut
import pytest

from dan.fakes.terminals import FakeTerminals
from dan.model.terminal_event import TerminalEvent
from dan.seat.turn_end import TurnEnd


@pytest.mark.parametrize(
    ("reports", "feed", "after_turn", "expected"),
    [
        pytest.param(
            [("t1", "working", "old"), ("t1", "done", "hi")],
            None, 0, (1, "done", "hi"), id="done-message",
        ),
        pytest.param(
            [("t1", "working", ""), ("t1", "error", "failed")],
            None, 0, (1, "error", "failed"), id="error",
        ),
        pytest.param(
            [("t2", "working", ""), ("t2", "done", "other"),
             ("t1", "working", ""), ("t1", "done", "mine")],
            None, 0, (1, "done", "mine"), id="skip-other-seat",
        ),
        pytest.param(
            [("t1", "working", ""), ("t1", "done", "")],
            None, 0, (1, "done", ""), id="empty-message",
        ),
        pytest.param(
            [("t1", "working", ""), ("t1", "done", "late")],
            [TerminalEvent(1, "missed")], 0, (1, "done", "late"),
            id="missed-completed-turn",
        ),
        pytest.param(
            [("t1", "working", ""), ("t1", "done", "late")],
            [TerminalEvent(1, "missed"), TerminalEvent(2, "turn", "t1", turn=2, state="done")],
            1, (2, "done", ""), id="missed-no-new-turn",
        ),
        pytest.param(
            [],
            [TerminalEvent(1, "turn", "t1", turn=1, state="done"),
             TerminalEvent(2, "turn", "t1", turn=2, state="done")],
            1, (2, "done", ""), id="skip-prior-turn",
        ),
        pytest.param(
            [],
            [TerminalEvent(1, "turn", "t1", turn=2, state=None),
             TerminalEvent(2, "turn", "t1", turn=3, state="done")],
            1, (3, "done", ""), id="null-state-then-state",
        ),
        pytest.param(
            [], [TerminalEvent(1, "turn", "t1", turn=2, state=None)],
            1, None, id="null-state-only",
        ),
    ],
)
def test_turn_end_read(reports, feed, after_turn, expected):
    terminals = FakeTerminals()
    events = terminals.events(labels={"dan.team": "team"})
    seat = terminals.run("seat", "/tmp", ["agent"], labels={"dan.team": "team", "dan.seat": "seat"})
    terminals.run("other", "/tmp", ["agent"], labels={"dan.team": "team", "dan.seat": "other"})
    for address, state, msg in reports:
        terminals.report(address, state, msg=msg)
    if feed is not None:
        events = iter(feed)

    assert TurnEnd.read(terminals, events, seat.address, after_turn) == (
        TurnEnd(*expected) if expected is not None else None
    )
