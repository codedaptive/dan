# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock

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
    ("read-display-own", "kong", "Kong"),
    ("read-own", "kong", ""),
    ("read-missing", "kong", ""),
    ("read-team-other", "orc", "kong"),
    ("read-display-other", "orc", "Kong"),
    ("refused-own-other", "kong", "orc"),
    ("cutover-other", "orc", "kong"),
    ("cutover-own", "kong", ""),
    ("refused-runner", "runner", None),
    ("refused-checker", "checker", None),
    ("missing-caller", None, None),
    ("missing-caller-read", None, ""),
    ("unknown-caller", "outsider", None),
    ("down-write", "orc", None),
    ("down-read", "orc", ""),
])
def test_cmd_handoff(memory_verbs, memory_refusal, case, session, read):
    roles = {"orc": "repo-orchestrator", "kong": "spec-guard", "runner": "test-runner",
             "checker": "spec-guard-check"}
    s = memory_verbs(session, down=case.startswith("down"), roles=roles)
    if case in ("read-display-own", "read-own", "read-team-other", "read-display-other"):
        s.team.memory.write_handoff(Handoff("kong", "2025-12-31", "Kong's handoff"))
    check_kwargs = {"target": "kong" if case in ("read-team-other", "read-display-other", "cutover-other") else None}
    if case in ("cutover-own", "cutover-other", "refused-own-other"):
        key = "orc" if case == "refused-own-other" else "kong"
        old_file = s.team.ports.seats.launch_target(None, key).session_dir / "ledger" / "reports" / "handoff.md"
        loop.write(old_file, "Old file handoff", mtime=1_764_547_200)
    args = SimpleNamespace(read=read, text="body\nsecond line")
    if case in ("cutover-own", "cutover-other"):
        assert s.team.memory.handoff("kong") is None
        s.team.memory.write_handoff = Mock(wraps=s.team.memory.write_handoff)
        cmd_handoff(s.ports, s.team, None, args)
        s.ports.memory_check.assert_called_once_with("repo", "handoff", "read", **check_kwargs)
        assert s.output == ["Old file handoff"]
        assert s.team.memory.handoff("kong") == Handoff("kong", "2026-01-01", "Old file handoff")
        assert loop.files.read_text(old_file) == "Old file handoff"
        loop.write(old_file, "Changed file handoff")
        cmd_handoff(s.ports, s.team, None, args)
        assert s.output == ["Old file handoff", "Old file handoff"]
        s.team.memory.write_handoff.assert_called_once()
        assert loop.files.read_text(old_file) == "Changed file handoff"
        return
    if case == "refused-own-other":
        memory_refusal(s, cmd_handoff, args, "handoff", ("repo", "handoff", "read"), {"target": "orc"})
        assert s.team.memory.handoff("orc") is None
        assert loop.files.read_text(old_file) == "Old file handoff"
        return
    if case == "missing-caller-read":
        memory_refusal(s, cmd_handoff, args, "handoff", ("repo", "handoff", "read"))
        return
    if case.startswith("refused") or case == "missing-caller":
        memory_refusal(s, cmd_handoff, args, "handoff", ("repo", "handoff", "read-write"))
        return
    if case.startswith("down") or case == "unknown-caller":
        with pytest.raises(SystemExit) as exc:
            cmd_handoff(s.ports, s.team, None, args)
        assert isinstance(exc.value.code, str)
        assert ("store down" if case.startswith("down") else "CODETEAM_SESSION=outsider names no session of team") in exc.value.code
        if case == "unknown-caller":
            assert "nothing was written" in exc.value.code
            assert s.team.memory.handoff("orc") is None
        assert not s.output and not loop.files.list_folder(loop.root)
        return
    cmd_handoff(s.ports, s.team, None, args)
    if read is None:
        s.ports.memory_check.assert_called_once_with("repo", "handoff", "read-write", target=None)
        assert s.team.memory.handoff("orc") == Handoff("orc", "2026-01-01", "body\nsecond line")
    else:
        s.ports.memory_check.assert_called_once_with("repo", "handoff", "read", **check_kwargs)
        assert s.output == (["No handoff for Kong."] if case == "read-missing" else ["Kong's handoff"])


@pytest.mark.parametrize("case,session,by,who", [
    ("caller", "orc", None, "orc"),
    ("spec-guard", "kong", None, "kong"),
    ("override", "orc", "Alice", "Alice"),
    ("replace", "orc", None, "orc"),
    ("refused-policy", "kong", None, None),
    ("refused-missing-role", "missing", None, None),
    ("refused-runner", "runner", None, None),
    ("refused-checker", "checker", None, None),
    ("missing-caller", None, None, None),
    ("unknown-caller-override", "outsider", "Alice", None),
    ("down", "orc", None, None),
    ("central-refused", "coord", None, None),
    ("central-missing", "orc", None, None),
    ("central-granted", "orc", None, "orc"),
])
def test_cmd_decide(memory_verbs, memory_refusal, case, session, by, who):
    roles = {"orc": "repo-orchestrator", "kong": "spec-guard", "runner": "test-runner",
             "checker": "spec-guard-check", "missing": "unlisted", "coord": "zone-coordinator"}
    table = None
    if case == "refused-policy":
        table = {"repo-orchestrator": {"repo": "read-write", "central": "read-write", "handoff": "team"},
                 "spec-guard": {"repo": "none", "central": "none", "handoff": "own"},
                 "spec-guard-check": {"repo": "none", "central": "none", "handoff": "none"},
                 "test-runner": {"repo": "none", "central": "none", "handoff": "none"}}
    s = memory_verbs(session, down=case == "down", roles=roles, table=table,
                     central=("missing" if case == "central-missing" else "fake" if case.startswith("central-") else None))
    if case == "replace":
        s.team.memory.decide(Decision("scope", "2025-12-31", "Bob", "old choice"))
    args = SimpleNamespace(subject="scope", text=["new", "choice"], by=by, scope="repo")
    if case.startswith("central-"):
        args.scope = "central"
        if case == "central-refused":
            memory_refusal(s, cmd_decide, args, "decide", ("central", "decision", "read-write"))
            return
        if case == "central-missing":
            with pytest.raises(SystemExit) as exc:
                cmd_decide(s.ports, s.team, None, args)
            assert str(exc.value).startswith("codeteam2 decide:")
            assert str(loop.root / "machine.toml") in str(exc.value) and "[memory.central]" in str(exc.value)
            assert s.team.memory.decisions(replaced=True) == [] and not s.output
        else:
            cmd_decide(s.ports, s.team, None, args)
            assert s.team.central_memory.decisions() == [Decision("scope", "2026-01-01", "orc", "new choice")]
            assert s.team.memory.decisions(replaced=True) == []
        s.ports.memory_check.assert_called_once_with("central", "decision", "read-write", target=None)
        return
    if case.startswith("refused") or case in ("missing-caller", "unknown-caller-override"):
        memory_refusal(s, cmd_decide, args, "decide", ("repo", "decision", "read-write"))
        return
    if case == "down":
        with pytest.raises(SystemExit) as exc:
            cmd_decide(s.ports, s.team, None, args)
        assert isinstance(exc.value.code, str) and "store down" in exc.value.code
        assert not s.output and not loop.files.list_folder(loop.root)
        return
    cmd_decide(s.ports, s.team, None, args)
    s.ports.memory_check.assert_called_once_with("repo", "decision", "read-write", target=None)
    expected = [Decision("scope", "2026-01-01", who, "new choice")]
    if case == "replace":
        expected.append(Decision("scope", "2025-12-31", "Bob", "old choice", "2026-01-01"))
    assert s.team.memory.decisions(replaced=True) == expected


@pytest.mark.parametrize("case,session,words,replaced,expected", [
    ("current", "orc", [], False, ["- scope plan | 2026-01-01 | orc | new choice", "- other | 2025-12-30 | Bob | other choice"]),
    ("spec-guard", "kong", [], False, ["- scope plan | 2026-01-01 | orc | new choice", "- other | 2025-12-30 | Bob | other choice"]),
    ("filtered", "orc", ["scope", "plan"], False, ["- scope plan | 2026-01-01 | orc | new choice"]),
    ("replaced", "orc", ["scope"], True, ["- scope plan | 2026-01-01 | orc | new choice", "- scope plan | 2025-12-31 | Bob | old choice | replaced 2026-01-01"]),
    ("refused-runner", "runner", [], False, []),
    ("refused-checker", "checker", [], False, []),
    ("missing-caller", None, [], False, []),
    ("down", "orc", [], False, []),
    ("central-refused", "coord", [], False, []),
    ("central-missing", "orc", [], False, []),
    ("central-granted", "orc", [], False, ["- central | 2025-12-31 | orc | central choice"]),
])
def test_cmd_decisions(memory_verbs, memory_refusal, case, session, words, replaced, expected):
    roles = {"orc": "repo-orchestrator", "kong": "spec-guard", "runner": "test-runner", "checker": "spec-guard-check", "coord": "zone-coordinator"}
    s = memory_verbs(session, down=case == "down", roles=roles,
                     central=("missing" if case == "central-missing" else "fake" if case.startswith("central-") else None))
    if case != "down":
        s.team.memory.decide(Decision("other", "2025-12-30", "Bob", "other choice"))
        s.team.memory.decide(Decision("scope plan", "2025-12-31", "Bob", "old choice"))
        s.team.memory.decide(Decision("scope plan", "2026-01-01", "orc", "new choice"))
    args = SimpleNamespace(words=words, replaced=replaced, scope="repo")
    if case.startswith("central-"):
        args.scope = "central"
        if case == "central-refused":
            memory_refusal(s, cmd_decisions, args, "decisions", ("central", "decision", "read"))
            return
        before = s.team.memory.decisions(replaced=True)
        if case == "central-missing":
            with pytest.raises(SystemExit) as exc:
                cmd_decisions(s.ports, s.team, None, args)
            assert str(exc.value).startswith("codeteam2 decisions:")
            assert str(loop.root / "machine.toml") in str(exc.value) and "[memory.central]" in str(exc.value)
            assert not s.output
        else:
            s.team.central_memory.decide(Decision("central", "2025-12-31", "orc", "central choice"))
            cmd_decisions(s.ports, s.team, None, args)
            assert "\n".join(s.output).splitlines() == expected
        assert s.team.memory.decisions(replaced=True) == before
        s.ports.memory_check.assert_called_once_with("central", "decision", "read", target=None)
        return
    if case.startswith("refused") or case == "missing-caller":
        memory_refusal(s, cmd_decisions, args, "decisions", ("repo", "decision", "read"))
        return
    if case == "down":
        with pytest.raises(SystemExit) as exc:
            cmd_decisions(s.ports, s.team, None, args)
        assert isinstance(exc.value.code, str) and "store down" in exc.value.code
        assert not s.output and not loop.files.list_folder(loop.root)
        return
    cmd_decisions(s.ports, s.team, None, args)
    s.ports.memory_check.assert_called_once_with("repo", "decision", "read", target=None)
    assert "\n".join(s.output).splitlines() == expected


@pytest.mark.parametrize("case,session,text", [
    ("set-caller", "orc", ["on", "track"]),
    ("set-spec-guard", "kong", ["on", "track"]),
    ("read-who", "orc", []),
    ("read-no-who", "orc", []),
    ("read-spec-guard", "kong", []),
    ("read-missing", "orc", []),
    ("refused-runner-write", "runner", ["on", "track"]),
    ("refused-runner-read", "runner", []),
    ("refused-checker-write", "checker", ["on", "track"]),
    ("refused-checker-read", "checker", []),
    ("missing-caller", None, ["on", "track"]),
    ("down-set", "orc", ["on", "track"]),
    ("down-read", "orc", []),
    ("central-refused", "coord", []),
    ("central-missing", "orc", []),
    ("central-granted", "orc", []),
    ("central-set", "orc", ["on", "track"]),
])
def test_cmd_milestone_status(memory_verbs, memory_refusal, case, session, text):
    roles = {"orc": "repo-orchestrator", "kong": "spec-guard", "runner": "test-runner", "checker": "spec-guard-check", "coord": "zone-coordinator"}
    s = memory_verbs(session, down=case.startswith("down"), roles=roles,
                     central=("missing" if case == "central-missing" else "fake" if case.startswith("central-") else None))
    if case in ("read-who", "read-no-who", "read-spec-guard"):
        s.team.memory.set_milestone_status(MilestoneStatus("2025-12-31", "" if case == "read-no-who" else "Bob", "previous status"))
    if case in ("set-caller", "set-spec-guard"):
        s.team.memory.set_milestone_status = Mock(wraps=s.team.memory.set_milestone_status)
    args = SimpleNamespace(text=text, scope="repo")
    if case.startswith("central-"):
        args.scope = "central"
        if case == "central-refused":
            memory_refusal(s, cmd_milestone_status, args, "milestone-status", ("central", "milestone_status", "read"))
            return
        s.team.memory.set_milestone_status(MilestoneStatus("2025-12-30", "kong", "repo status"))
        if case == "central-missing":
            with pytest.raises(SystemExit) as exc:
                cmd_milestone_status(s.ports, s.team, None, args)
            assert str(exc.value).startswith("codeteam2 milestone-status:")
            assert str(loop.root / "machine.toml") in str(exc.value) and "[memory.central]" in str(exc.value)
            assert not s.output
        elif case == "central-set":
            cmd_milestone_status(s.ports, s.team, None, args)
            assert s.team.central_memory.milestone_status() == MilestoneStatus("2026-01-01", "orc", "on track")
        else:
            s.team.central_memory.set_milestone_status(MilestoneStatus("2025-12-31", "orc", "central status"))
            cmd_milestone_status(s.ports, s.team, None, args)
            assert "\n".join(s.output).splitlines() == ["2025-12-31 | orc", "central status"]
        assert s.team.memory.milestone_status() == MilestoneStatus("2025-12-30", "kong", "repo status")
        s.ports.memory_check.assert_called_once_with("central", "milestone_status", "read-write" if text else "read", target=None)
        return
    if case.startswith("refused") or case == "missing-caller":
        memory_refusal(s, cmd_milestone_status, args, "milestone-status",
                       ("repo", "milestone_status", "read-write" if text else "read"))
        return
    if case.startswith("down"):
        with pytest.raises(SystemExit) as exc:
            cmd_milestone_status(s.ports, s.team, None, args)
        assert isinstance(exc.value.code, str) and "store down" in exc.value.code
        assert not s.output and not loop.files.list_folder(loop.root)
        return
    cmd_milestone_status(s.ports, s.team, None, args)
    s.ports.memory_check.assert_called_once_with("repo", "milestone_status", "read-write" if text else "read", target=None)
    if text:
        s.team.memory.set_milestone_status.assert_called_once_with(MilestoneStatus("2026-01-01", session, "on track"))
        status = s.team.memory.milestone_status()
        assert (status.date, status.text) == ("2026-01-01", "on track")
    else:
        expected = {"read-missing": ["No milestone status."], "read-no-who": ["2025-12-31", "previous status"]}
        assert "\n".join(s.output).splitlines() == expected.get(case, ["2025-12-31 | Bob", "previous status"])
