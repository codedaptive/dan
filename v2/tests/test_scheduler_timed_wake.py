# codechi:test zut
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.scheduler.runtime_timed_wake import timed_wake


class Row:
    def __init__(self, state):
        self.state = state

    def __getitem__(self, column):
        return {"state": self.state}[column]


@pytest.mark.parametrize("setting,present,steps,log_count", [
    pytest.param(30, True, [(1000, None, None, False, 0), (2799, None, None, False, 0),
                            (2800, None, None, False, 1), (4599, "delivered", None, False, 1),
                            (4600, None, None, False, 2)], 0, id="periods"),
    pytest.param(30, True, [(1000, None, None, False, 0), (2800, None, None, False, 1),
                            (4600, "queued", None, False, 1), (4601, "delivered", None, False, 2)],
                 0, id="queued"),
    pytest.param(30, True, [(1000, None, None, False, 0), (2800, None, None, False, 1),
                            (4600, "held", None, False, 1), (4601, "delivered", None, False, 2)],
                 0, id="held-mail"),
    pytest.param(30, True, [(1000, None, None, False, 0), (2800, None, "halted", False, 0),
                            (2801, None, None, False, 1)], 0, id="halted"),
    pytest.param(30, True, [(1000, None, None, False, 0), (2800, None, "down", False, 0),
                            (2801, None, None, False, 1)], 0, id="down"),
    pytest.param(30, True, [(1000, None, None, False, 0), (2800, None, "held", False, 0),
                            (2801, None, None, False, 1)], 0, id="held-seat"),
    pytest.param(None, True, [(1000, None, None, False, 0), (5000, None, None, False, 0)],
                 0, id="no-setting"),
    pytest.param(30, False, [(1000, None, None, False, 0), (5000, None, None, False, 0)],
                 0, id="no-session"),
    pytest.param(30, True, [(1000, None, None, False, 0), (2800, None, None, False, 1),
                            (4599, "delivered", None, True, 1), (4600, None, None, False, 2)],
                 0, id="restart"),
    *[pytest.param(value, True, [(1000, None, None, False, 0), (5000, None, None, False, 0)],
                   1, id=case) for value, case in [(0, "zero"), (-5, "negative"), ("30", "string"),
                                                  (True, "boolean"), (1.5, "float")]],
])
def test_timed_wake(setting, present, steps, log_count):
    mails, states, logs, control = [], {}, [], {"blocked": None}
    state = {}

    def add(channel, sender, kind, recipient, target, body):
        mails.append((channel, sender, kind, recipient, target, body))
        states[len(mails)] = "queued"
        return len(mails)

    def runtime():
        team = SimpleNamespace(
            data=SimpleNamespace(assistants={"director": {} if setting is None else {"timed_wake_min": setting}}),
            sessions=lambda: [SimpleNamespace(key="director", display="Director", kind="staff")] if present else [],
            held=lambda key: key == "director" and control["blocked"] == "held",
            halted=lambda: control["blocked"] == "halted", dir=Path("/team"),
        )
        return SimpleNamespace(team=team, files=SimpleNamespace(exists=lambda path: path == Path("/team/down")
                                                               and control["blocked"] == "down"),
                               store=SimpleNamespace(add=add, get=lambda mid: Row(states[mid])),
                               log=logs.append)

    rt = runtime()
    for now, mail_state, blocked, reload, count in steps:
        if mail_state is not None:
            states[len(mails)] = mail_state
        control["blocked"] = blocked
        if reload:
            state, rt = deepcopy(state), runtime()
        timed_wake(rt, state, now)
        assert mails == [("director", "codeteam", "REQUEST", "Director", "director",
                          "Timed check (every 30 min): do your full check.")] * count
    assert len(logs) == log_count
