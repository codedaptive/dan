# codechi:test zut
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from codeteam2.handoff_body import handoff_body
from dan.cli.cmd_handoff import cmd_handoff
from dan.cli.cmd_decide import cmd_decide
from dan.cli.cmd_decisions import cmd_decisions
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.model.decision import Decision
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.team.team import Team
from dan.testing import scheduler as loop


@pytest.mark.parametrize("case,session,read", [
    ("write", "orc", None),
    ("write-empty", "orc", None),
    ("write-whitespace", "orc", None),
    ("read-stale", "orc", ""),
    ("read-current", "orc", ""),
    ("read-equal", "orc", ""),
    ("read-observation-only", "orc", ""),
    ("read-no-turn", "orc", ""),
    ("read-display-own", "kong", "Kong"),
    ("read-own", "kong", ""),
    ("read-missing", "kong", ""),
    ("read-team-other", "orc", "kong"),
    ("read-display-other", "orc", "Kong"),
    ("refused-own-other", "kong", "orc"),
    ("refused-unknown", "kong", "Nobody"),
    ("old-file-untouched", "kong", ""),
    ("refused-runner", "runner", None),
    ("refused-checker", "checker", None),
    ("missing-caller", None, None),
    ("missing-caller-read", None, ""),
    ("unknown-caller", "outsider", None),
    ("down-write", "orc", None),
    ("down-read", "orc", ""),
])
def test_cmd_handoff(memory_verbs, memory_refusal, team_inputs, tmp_path, case, session, read):
    roles = {"orc": "repo-orchestrator", "kong": "spec-guard", "runner": "test-runner",
             "checker": "spec-guard-check"}
    s = memory_verbs(session, down=case.startswith("down"), roles=roles)
    loop.clock.wall_ns = 1_767_268_245_000_000_000
    freshness = {
        "read-stale": {"last_completed_turn_started_at": 1_767_225_601, "last_completed_turn": 1_767_225_599},
        "read-current": {"last_completed_turn_started_at": 1_767_225_599, "last_completed_turn": 1_767_225_650},
        "read-equal": {"last_completed_turn_started_at": 1_767_225_600, "last_completed_turn": 1_767_225_650},
        "read-observation-only": {"last_completed_turn": 1_767_225_650},
        "read-no-turn": {},
    }
    if case in freshness:
        team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}))
        team.memory = s.team.memory
        s.team = team
        team.save_state({"orc": freshness[case],
                         "other": {"last_completed_turn_started_at": 1_767_300_000}})
        team.memory.write_handoff(Handoff("orc", "2026-01-01T00:00:00Z", "own body\nsecond line"))
    if case in ("write", "write-empty", "write-whitespace"):
        s.team.memory.write_handoff(Handoff("orc", "2025-12-31T00:00:00Z", "previous body"))
        s.team.memory.write_handoff = Mock(wraps=s.team.memory.write_handoff)
    if case in ("read-display-own", "read-own", "read-team-other", "read-display-other"):
        s.team.memory.write_handoff(Handoff("kong", "2025-12-31T00:00:00Z", "Kong's handoff"))
    check_kwargs = {"target": "kong" if case in ("read-team-other", "read-display-other") else None}
    if case == "old-file-untouched":
        old_file = s.team.ports.seats.launch_target(None, "kong").session_dir / "ledger" / "reports" / "handoff.md"
        loop.write(old_file, b"Old file handoff\r\n")
        before = loop.files.read_bytes(old_file)
        assert s.team.memory.handoff("kong") is None
    args = SimpleNamespace(cmd="handoff", read=read, text="body\nsecond line")
    if case in ("write", "write-empty", "write-whitespace"):
        body = {"write": " \tbody\nsecond line\r\n ", "write-empty": "", "write-whitespace": " \t\n\r "}[case]
        handoff_body(args, StringIO(body))
    if case in ("write-empty", "write-whitespace"):
        with pytest.raises(SystemExit):
            cmd_handoff(s.ports, s.team, None, args)
        s.team.memory.write_handoff.assert_not_called()
        assert s.team.memory.handoff("orc") == Handoff("orc", "2025-12-31T00:00:00Z", "previous body")
        return
    if case == "read-stale":
        try:
            cmd_handoff(s.ports, s.team, None, args)
        except SystemExit as exc:
            s.output.append(str(exc))
        assert "stale" in "\n".join(s.output).lower()
        assert "own body" not in "\n".join(s.output)
        return
    if case in ("read-current", "read-equal", "read-observation-only", "read-no-turn"):
        cmd_handoff(s.ports, s.team, None, args)
        assert s.output == ["own body\nsecond line"]
        return
    if case == "refused-unknown":
        memory_refusal(s, cmd_handoff, args, "handoff", ("repo", "handoff", "read"), {"target": "Nobody"})
        return
    if case == "refused-own-other":
        memory_refusal(s, cmd_handoff, args, "handoff", ("repo", "handoff", "read"), {"target": "orc"})
        assert s.team.memory.handoff("orc") is None
        return
    if case == "missing-caller-read":
        memory_refusal(s, cmd_handoff, args, "handoff", ("repo", "handoff", "read"))
        return
    if case.startswith("refused") or case == "missing-caller":
        memory_refusal(s, cmd_handoff, args, "handoff", ("repo", "handoff", "read-write"))
        return
    if case == "unknown-caller":
        methods = ("handoff", "write_handoff", "decisions", "decide", "milestone_status", "set_milestone_status")
        spies = {name: Mock(wraps=getattr(s.team.memory, name)) for name in methods}
        for name, spy in spies.items():
            setattr(s.team.memory, name, spy)
    if case.startswith("down") or case == "unknown-caller":
        with pytest.raises(SystemExit) as exc:
            cmd_handoff(s.ports, s.team, None, args)
        assert isinstance(exc.value.code, str)
        assert ("store down" if case.startswith("down") else "CODETEAM_SESSION=outsider names no session of team") in exc.value.code
        if case == "unknown-caller":
            assert exc.value.code.endswith("; nothing was read or written.")
            assert all(not spy.called for spy in spies.values())
            s.ports.memory_check.assert_not_called()
            assert s.team.memory.handoff("orc") is None
        assert not s.output and not loop.files.list_folder(loop.root)
        return
    cmd_handoff(s.ports, s.team, None, args)
    if read is None:
        s.ports.memory_check.assert_called_once_with("repo", "handoff", "read-write", target=None)
        assert s.team.memory.handoff("orc") == Handoff("orc", "2026-01-01T11:50:45Z", " \tbody\nsecond line\r\n ")
    else:
        s.ports.memory_check.assert_called_once_with("repo", "handoff", "read", **check_kwargs)
        assert s.output == (["No handoff for Kong."] if case in ("read-missing", "old-file-untouched") else ["Kong's handoff"])
        if case == "old-file-untouched":
            assert s.team.memory.handoff("kong") is None
            assert loop.files.read_bytes(old_file) == before


@pytest.mark.parametrize("case,session,by,who", [
    ("caller", "orc", None, "orc"),
    ("spec-guard", "kong", None, "kong"),
    ("override", "orc", "Alice", "Alice"),
    ("replace", "orc", None, "orc"),
    ("refused-policy", "kong", None, None),
    ("refused-repo-read", "orc", None, None),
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
    if case == "refused-repo-read":
        table = {"repo-orchestrator": {"repo": "read", "central": "none", "handoff": "own"}}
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
    if case == "unknown-caller-override":
        with pytest.raises(SystemExit) as exc:
            cmd_decide(s.ports, s.team, None, args)
        assert str(exc.value).startswith("codeteam2 decide: CODETEAM_SESSION=outsider names no session of team ")
        assert str(exc.value).endswith("; nothing was read or written.")
        s.ports.memory_check.assert_not_called()
        assert s.team.memory.decisions(replaced=True) == [] and not s.output
        return
    if case.startswith("refused") or case == "missing-caller":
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
    ("refused-repo-read-write", "orc", ["on", "track"]),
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
    table = {"repo-orchestrator": {"repo": "read", "central": "none", "handoff": "own"}} if case == "refused-repo-read-write" else None
    s = memory_verbs(session, down=case.startswith("down"), roles=roles, table=table,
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
