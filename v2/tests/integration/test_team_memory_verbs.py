# codechi:test rit
from types import SimpleNamespace

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.cli.cmd_decide import cmd_decide
from dan.cli.cmd_decisions import cmd_decisions
from dan.cli.cmd_handoff import cmd_handoff
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.testing import scheduler as loop


def test_team_memory_verbs(tmp_path, memory_verbs):
    s = memory_verbs(memory=TeamMemoryFiles(LocalFiles(), tmp_path))
    cmd_handoff(s.ports, s.team, None, SimpleNamespace(read=None, text="handoff body"))
    cmd_handoff(s.ports, s.team, None, SimpleNamespace(read="", text=""))
    assert "handoff body" in "\n".join(s.output)
    s.output.clear()

    cmd_decide(s.ports, s.team, None, SimpleNamespace(subject="scope", text=["first", "choice"], by=None))
    loop.clock.wall_ns = 1_767_312_000_000_000_000
    cmd_decide(s.ports, s.team, None, SimpleNamespace(subject="scope", text=["second", "choice"], by=None))
    s.output.clear()
    cmd_decisions(s.ports, s.team, None, SimpleNamespace(words=["scope"], replaced=True))
    assert "\n".join(s.output).splitlines() == [
        "- scope | 2026-01-02 | orc | second choice",
        "- scope | 2026-01-01 | orc | first choice | replaced 2026-01-02",
    ]
    s.output.clear()

    cmd_milestone_status(s.ports, s.team, None, SimpleNamespace(text=["on", "track"]))
    cmd_milestone_status(s.ports, s.team, None, SimpleNamespace(text=[]))
    assert "on track" in "\n".join(s.output)
