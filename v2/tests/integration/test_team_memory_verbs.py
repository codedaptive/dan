# codechi:test rit
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.cli.cmd_decide import cmd_decide
from dan.cli.cmd_decisions import cmd_decisions
from dan.cli.cmd_handoff import cmd_handoff
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.testing import scheduler as loop


@pytest.mark.parametrize(
    "other_seat, by, handoff, decisions",
    [
        pytest.param(False, None, "handoff body", [
            "- scope | 2026-01-02 | orc | second choice",
            "- scope | 2026-01-01 | orc | first choice | replaced 2026-01-02",
        ], id="self-and-caller"),
        pytest.param(True, None, "kong handoff", [
            "- scope | 2026-01-02 | orc | second choice",
            "- scope | 2026-01-01 | orc | first choice | replaced 2026-01-02",
        ], id="read-other-seat"),
        pytest.param(False, "Designer", "handoff body", [
            "- scope | 2026-01-02 | orc | second choice",
            "- scope | 2026-01-01 | Designer | first choice | replaced 2026-01-02",
        ], id="decide-by"),
    ],
)
def test_team_memory_verbs(tmp_path, memory_verbs, other_seat, by, handoff, decisions):
    memory = TeamMemoryFiles(LocalFiles(), tmp_path)
    s = memory_verbs(memory=memory)
    cmd_handoff(s.ports, s.team, None, SimpleNamespace(read=None, text="handoff body"))
    if other_seat:
        other = memory_verbs(session="kong", memory=memory)
        cmd_handoff(other.ports, other.team, None, SimpleNamespace(read=None, text="kong handoff"))
    cmd_handoff(s.ports, s.team, None, SimpleNamespace(read="kong" if other_seat else "", text=""))
    assert "\n".join(s.output) == handoff
    s.output.clear()

    cmd_decide(s.ports, s.team, None, SimpleNamespace(subject="scope", text=["first", "choice"], by=by, scope="repo"))
    if by is not None:
        assert s.output == ["- scope | 2026-01-01 | Designer | first choice"]
    loop.clock.wall_ns = 1_767_312_000_000_000_000
    cmd_decide(s.ports, s.team, None, SimpleNamespace(subject="scope", text=["second", "choice"], by=None, scope="repo"))
    s.output.clear()
    cmd_decisions(s.ports, s.team, None, SimpleNamespace(words=["scope"], replaced=True, scope="repo"))
    assert "\n".join(s.output).splitlines() == decisions
    s.output.clear()

    cmd_milestone_status(s.ports, s.team, None, SimpleNamespace(text=["on", "track"], scope="repo"))
    cmd_milestone_status(s.ports, s.team, None, SimpleNamespace(text=[], scope="repo"))
    assert "on track" in "\n".join(s.output)
