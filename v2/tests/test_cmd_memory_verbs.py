# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.cli.cmd_handoff import cmd_handoff
from dan.cli.cmd_decide import cmd_decide
from dan.cli.cmd_decisions import cmd_decisions
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.model.decision import Decision
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.testing import scheduler as loop


@pytest.mark.parametrize("case,session,read", [
    ("write", "orc", None),
    ("missing-caller", None, None),
    ("unknown-caller", "outsider", None),
    ("read-key", "orc", "kong"),
    ("read-display", "orc", "Kong"),
    ("read-own", "kong", ""),
    ("read-missing", "orc", "kong"),
    ("down-write", "orc", None),
    ("down-read", "orc", "kong"),
])
def test_cmd_handoff(memory_verbs, case, session, read):
    s = memory_verbs(session, down=case.startswith("down"))
    if case.startswith("read-") and case != "read-missing":
        s.team.memory.write_handoff(Handoff("kong", "2025-12-31", "Kong's handoff"))
    args = SimpleNamespace(read=read, text="body\nsecond line")
    if case.startswith("down") or case in ("missing-caller", "unknown-caller"):
        with pytest.raises(SystemExit) as exc:
            cmd_handoff(s.ports, s.team, None, args)
        assert exc.value.code not in (None, 0)
        if case.startswith("down"):
            assert isinstance(exc.value.code, str) and "store down" in exc.value.code
        else:
            assert s.team.memory.handoff("orc") is None
        assert not s.output
        assert not loop.files.list_folder(loop.root)
        s.ports.post.assert_not_called()
        s.ports.open_team.assert_not_called()
    else:
        cmd_handoff(s.ports, s.team, None, args)
        if case == "write":
            assert s.team.memory.handoff("orc") == Handoff("orc", "2026-01-01", "body\nsecond line")
        else:
            assert ("No handoff" if case == "read-missing" else "Kong's handoff") in "\n".join(s.output)


@pytest.mark.parametrize("case,session,by,who", [
    ("caller", "orc", None, "orc"),
    ("override", "orc", "Alice", "Alice"),
    ("unknown-caller-override", "outsider", "Alice", None),
    ("default", None, None, "Bob"),
    ("replace", "orc", None, "orc"),
    ("down", "orc", None, "orc"),
])
def test_cmd_decide(memory_verbs, case, session, by, who):
    s = memory_verbs(session, down=case == "down")
    if case == "replace":
        s.team.memory.decide(Decision("scope", "2025-12-31", "Bob", "old choice"))
    args = SimpleNamespace(subject="scope", text=["new", "choice"], by=by)
    if case == "unknown-caller-override":
        with pytest.raises(SystemExit):
            cmd_decide(s.ports, s.team, None, args)
        assert s.team.memory.decisions(replaced=True) == []
    elif case == "down":
        with pytest.raises(SystemExit) as exc:
            cmd_decide(s.ports, s.team, None, args)
        assert isinstance(exc.value.code, str) and "store down" in exc.value.code
        assert not s.output and not loop.files.list_folder(loop.root)
        s.ports.post.assert_not_called()
        s.ports.open_team.assert_not_called()
    else:
        cmd_decide(s.ports, s.team, None, args)
        expected = [Decision("scope", "2026-01-01", who, "new choice")]
        if case == "replace":
            expected.append(Decision("scope", "2025-12-31", "Bob", "old choice", "2026-01-01"))
        assert s.team.memory.decisions(replaced=True) == expected


@pytest.mark.parametrize("case,words,replaced,expected", [
    ("current", [], False, ["- scope plan | 2026-01-01 | orc | new choice", "- other | 2025-12-30 | Bob | other choice"]),
    ("filtered", ["scope", "plan"], False, ["- scope plan | 2026-01-01 | orc | new choice"]),
    ("replaced", ["scope"], True, ["- scope plan | 2026-01-01 | orc | new choice", "- scope plan | 2025-12-31 | Bob | old choice | replaced 2026-01-01"]),
    ("down", [], False, []),
])
def test_cmd_decisions(memory_verbs, case, words, replaced, expected):
    s = memory_verbs(down=case == "down")
    if case != "down":
        s.team.memory.decide(Decision("other", "2025-12-30", "Bob", "other choice"))
        s.team.memory.decide(Decision("scope plan", "2025-12-31", "Bob", "old choice"))
        s.team.memory.decide(Decision("scope plan", "2026-01-01", "orc", "new choice"))
    args = SimpleNamespace(words=words, replaced=replaced)
    if case == "down":
        with pytest.raises(SystemExit) as exc:
            cmd_decisions(s.ports, s.team, None, args)
        assert isinstance(exc.value.code, str) and "store down" in exc.value.code
        assert not s.output and not loop.files.list_folder(loop.root)
        s.ports.post.assert_not_called()
        s.ports.open_team.assert_not_called()
    else:
        cmd_decisions(s.ports, s.team, None, args)
        assert "\n".join(s.output).splitlines() == expected


@pytest.mark.parametrize("case,session,text", [
    ("set-caller", "orc", ["on", "track"]),
    ("set-default", None, ["on", "track"]),
    ("read", "orc", []),
    ("read-missing", "orc", []),
    ("down-set", "orc", ["on", "track"]),
    ("down-read", "orc", []),
])
def test_cmd_milestone_status(memory_verbs, case, session, text):
    s = memory_verbs(session, down=case.startswith("down"))
    if case == "read":
        s.team.memory.set_milestone_status(MilestoneStatus("2025-12-31", "Bob", "previous status"))
    args = SimpleNamespace(text=text)
    if case.startswith("down"):
        with pytest.raises(SystemExit) as exc:
            cmd_milestone_status(s.ports, s.team, None, args)
        assert isinstance(exc.value.code, str) and "store down" in exc.value.code
        assert not s.output and not loop.files.list_folder(loop.root)
        s.ports.post.assert_not_called()
        s.ports.open_team.assert_not_called()
    else:
        cmd_milestone_status(s.ports, s.team, None, args)
        if text:
            assert s.team.memory.milestone_status() == MilestoneStatus("2026-01-01", "Bob" if session is None else "orc", "on track")
        else:
            assert ("previous status" if case == "read" else "No milestone status") in "\n".join(s.output)
