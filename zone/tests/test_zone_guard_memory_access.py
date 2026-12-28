# codechi:test zut
from pathlib import Path

import pytest

from dan.hooks.zone_guard.memory_path import memory_path
from dan.hooks.zone_guard.memory_refusal import memory_refusal


DEVLOP = Path("/devlop")
TEAM = Path("/devlop/team-alpha/team")


@pytest.mark.parametrize("path, team_home, devlop, own_home, expected", [
    pytest.param("/devlop/team-alpha/team/ledger/handoffs/orc.md", TEAM, DEVLOP, None, ("handoff", "orc"), id="own-handoff"),
    pytest.param("/devlop/team-alpha/team/ledger/handoffs/simms.md", TEAM, DEVLOP, None, ("handoff", "simms"), id="other-handoff"),
    pytest.param("/devlop/team-beta/team/ledger/decisions.md", TEAM, DEVLOP, None, ("ledger", "team-beta"), id="other-ledger"),
    pytest.param("/devlop/team-beta/team/ledger", TEAM, DEVLOP, None, ("ledger", "team-beta"), id="other-ledger-folder"),
    pytest.param("/devlop/team-alpha/team/ledger/decisions.md", TEAM, DEVLOP, None, None, id="own-ledger"),
    pytest.param("/devlop/team-alpha/workcrews/hooks/ledger/x", TEAM, DEVLOP, None, None, id="lane-ledger"),
    pytest.param("/devlop/team-alpha/team/ledger/handoffs/a/b.md", TEAM, DEVLOP, None, None, id="nested-handoff"),
    pytest.param("/devlop/team-alpha/team/Ledger/Handoffs/orc.md", TEAM, DEVLOP, None, ("handoff", "orc"), id="case-folded"),
    pytest.param("/devlop/team-alpha/team/ledger/handoffs/orc.md", None, DEVLOP, None, None, id="missing-homes"),
    pytest.param("/devlop/team-alpha/design/Orc/ledger/reports/handoff.md", TEAM, DEVLOP, Path("/devlop/team-alpha/design/Orc"), ("handoff", "orc"), id="own-old-handoff"),
    pytest.param("/devlop/team-alpha/design/Orc/ledger/reports/handoff.md.aside", TEAM, DEVLOP, Path("/devlop/team-alpha/design/Orc"), ("handoff", "orc"), id="own-old-handoff-aside"),
    pytest.param("/devlop/team-alpha/workcrews/hooks/ledger/reports/handoff.md.aside", TEAM, DEVLOP, Path("/devlop/team-alpha/design/Orc"), ("old-handoff", "hooks"), id="other-old-handoff-aside"),
    pytest.param("/devlop/team-alpha/design/Orc/ledger/reports/handoff-notes.md", TEAM, DEVLOP, Path("/devlop/team-alpha/design/Orc"), None, id="reports-handoff-notes"),
    pytest.param("/devlop/team-alpha/design/Orc/ledger/reports/status.md", TEAM, DEVLOP, Path("/devlop/team-alpha/design/Orc"), None, id="reports-status"),
    pytest.param("/devlop/team-alpha/design/ORC/Ledger/Reports/Handoff.md", TEAM, DEVLOP, Path("/devlop/team-alpha/design/Orc"), ("handoff", "orc"), id="own-old-case-folded"),
    pytest.param("/devlop/team-alpha/workcrews/hooks/ledger/reports/handoff.md", TEAM, DEVLOP, Path("/devlop/team-alpha/design/Orc"), ("old-handoff", "hooks"), id="other-old-handoff"),
    pytest.param("/devlop/team-alpha/design/Orc/ledger/reports/handoff.md", TEAM, DEVLOP, None, ("old-handoff", "Orc"), id="old-handoff-no-own-home"),
    pytest.param("/devlop/team-alpha/design/Orc/ledger/reports/handoff.md", None, None, Path("/devlop/team-alpha/design/Orc"), ("handoff", "orc"), id="own-old-no-team-root"),
    pytest.param("/devlop/team-alpha/workcrews/hooks/ledger/reports/handoff.md", None, None, Path("/devlop/team-alpha/design/Orc"), ("old-handoff", "hooks"), id="other-old-no-team-root"),
    pytest.param("/elsewhere/ledger/reports/handoff.md", TEAM, DEVLOP, Path("/devlop/team-alpha/design/Orc"), ("old-handoff", "elsewhere"), id="old-handoff-outside-devlop"),
])
def test_memory_path(path, team_home, devlop, own_home, expected):
    assert memory_path(path, team_home=team_home, devlop=devlop, own_home=own_home, seat="orc") == expected


@pytest.mark.parametrize("found, how, agent, answer, calls_expected, expected", [
    pytest.param(("handoff", "orc"), "read", None, None, [("repo", "handoff", "read", None, None)], None, id="own-read-allowed"),
    pytest.param(("handoff", "orc"), "write", None, None, [("repo", "handoff", "read-write", None, None)], None, id="own-write-allowed"),
    pytest.param(("handoff", "orc"), "write", None, "write denied", [("repo", "handoff", "read-write", None, None)],
                 "`/example/memory.md` is this seat's handoff: write denied (herdr-core §10.8.3)", id="own-write-refused"),
    pytest.param(("handoff", "orc"), "read", None, "read denied", [("repo", "handoff", "read", None, None)],
                 "`/example/memory.md` is this seat's handoff: read denied (herdr-core §10.8.3)", id="own-read-refused"),
    pytest.param(("handoff", "simms"), "read", None, None, [("repo", "handoff", "read", "simms", None)], None, id="other-read-allowed"),
    pytest.param(("handoff", "simms"), "read", None, "read denied", [("repo", "handoff", "read", "simms", None)],
                 "`/example/memory.md` is another seat's handoff (simms): read denied (herdr-core §10.8.3)", id="other-read-refused"),
    pytest.param(("handoff", "simms"), "write", None, "write denied", [("repo", "handoff", "read-write", "simms", None)],
                 "`/example/memory.md` is another seat's handoff (simms): write denied (herdr-core §10.8.3)", id="other-write-refused"),
    pytest.param(("handoff", "orc"), "read", "request-lead", None, [("repo", "handoff", "read", None, "request-lead")], None, id="subagent-own-allowed"),
    pytest.param(("handoff", "simms"), "read", "request-lead", None, [("repo", "handoff", "read", "simms", "request-lead")], None, id="subagent-other-read"),
    pytest.param(("handoff", "orc"), "write", "request-lead", "write denied", [("repo", "handoff", "read-write", None, "request-lead")],
                 "`/example/memory.md` is this seat's handoff: write denied (herdr-core §10.8.3)", id="subagent-own-refused"),
    pytest.param(("handoff", "orc"), "write", "", None, [],
                 "`/example/memory.md` is this seat's handoff: the payload names no agent type, so the memory check cannot narrow this subagent (herdr-core §10.8.3)", id="subagent-missing-type"),
    pytest.param(("ledger", "team-beta"), "read", None, None, [],
                 "`/example/memory.md` is another team's ledger (team-beta): no role reads or writes it (herdr-core §10.8.3)", id="other-ledger"),
    pytest.param(("old-handoff", "hooks"), "read", None, None, [],
                 "`/example/memory.md` is an old handoff file, and no seat of this team has `hooks` as its home, so the zone guard refuses it (herdr-core §10.8.3)", id="other-old-handoff"),
    pytest.param(("handoff", "orc"), "read", None, RuntimeError("down"), [("repo", "handoff", "read", None, None)],
                 "`/example/memory.md` is this seat's handoff: the memory check failed: down (herdr-core §10.8.3)", id="check-raises"),
])
def test_memory_refusal(found, how, agent, answer, calls_expected, expected):
    calls = []

    def check(scope, kind, action, *, target, agent):
        calls.append((scope, kind, action, target, agent))
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert memory_refusal(found, "/example/memory.md", how, "orc", agent, check) == expected
    assert calls == calls_expected
