# codechi:test zit
"""Exercise G6 and G8 with an in-memory command table and team."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.records import evidence, notices
from dan.model.errors import JjError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.fixture
def landing():
    ports = folder_case(out=Mock(return_value="tip"),
                        landing_members=lambda row: row["members"],
                        team_env=lambda team, mode: {"MODE": mode},
                        find_tool=lambda name: (name, ()))
    team = RequestTeam(ports)
    team.integration = "staging"
    team.m = {"land": {"root_files": ["jin.toml"]}}
    return ports, team


@pytest.mark.parametrize("comments,passed,same,members,expected", [
    (False, False, False, [], None),
    (True, True, True, [{}], "comments-only"),
    (False, True, True, [{"no_build": True}], "comments-only"),
    (False, True, True, [{"no_build": True}, {}], "g7-no-new-failure"),
    (False, True, False, [{}], "g7-passed"),
])
def test_publish_evidence(landing, comments, passed, same, members, expected):
    ports, team = landing
    team.m.clear()
    wuji = ports.history.wuji
    ports.out.return_value = wuji.integration
    evidence.record_publish_evidence(ports, team, {"members": members}, passed, comments, same)
    if expected:
        ports.out.assert_called_once_with(team.repo, "rev-parse", "refs/heads/staging")
        assert wuji.evidence == {wuji.integration: {expected}}
    else:
        ports.out.assert_not_called()
        assert wuji.evidence == {}


@pytest.mark.parametrize("code", [3, 4, 5])
def test_evidence_refusal(landing, code, capsys):
    ports, team = landing
    error = JjError("refused")
    error.answer = {"exit": code}
    ports.history.wuji.add_evidence = Mock(side_effect=error)
    with pytest.raises(SystemExit if code == 3 else JjError) as exc:
        evidence.add_evidence(ports, team, "approval", "abc")
    if code == 3:
        assert exc.value.code == 3
        assert capsys.readouterr().err == "landing stopped: ccwuji refused evidence approval on abc: refused\n"
    else:
        assert exc.value is error


@pytest.mark.parametrize("origin", ["other", "", "tip"])
def test_finish_checks_origin(landing, origin, capsys):
    ports, team = landing
    ports.git = Mock(return_value=SimpleNamespace(stdout=origin, returncode=0))
    row = {"g7_tested": "tip", "result_ids": []}
    if origin == "other":
        with pytest.raises(SystemExit) as exc:
            evidence.wuji_published(ports, team, row, "verdict")
        assert exc.value.code == 3
    else:
        assert evidence.wuji_published(ports, team, row, "verdict") == "tip"
        assert ("not read" in capsys.readouterr().err) == (not origin)
    assert ports.git.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"


@pytest.mark.parametrize("configured,deadline", [(None, False), (7, False), (None, True), (7, True)])
def test_finish_origin_remote_timeout(landing, configured, deadline, capsys):
    ports, team = landing
    if configured is not None:
        team.m["land"]["git_remote_timeout_seconds"] = configured
    del ports.out
    ports.proc.programs["git"] = lambda inv: (121 if deadline and inv.argv[1] == "ls-remote" else 0,
                                                Result(0, b"tip\n"))
    ports.proc.run = Mock(wraps=ports.proc.run)
    assert evidence.wuji_published(ports, team, {"g7_tested": "tip", "result_ids": []}, "verdict") == "tip"
    calls = ports.proc.run.call_args_list
    assert [c.args[0][1] for c in calls] == ["rev-parse", "rev-parse", "ls-remote"]
    assert [c.kwargs.get("timeout") for c in calls] == [None, None, configured or 120]
    if deadline:
        assert f"timed out after {configured or 120}s" in capsys.readouterr().err


def test_ready_to_builder(landing):
    _, team = landing
    team.notify = Mock()
    notices.ready_to_builder(team, "api", "c", "tip")
    team.notify.assert_not_called()
    team.m["assistants"] = [{"name": "builder", "agent": "integration-builder"}]
    notices.ready_to_builder(team, "api", "c", "tip")
    team.notify.assert_called_once_with("builder", "READY", "approved c from zone/api at tip: it waits to land")


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, evidence, 'git', 'out')


@pytest.mark.parametrize("receipt", ["2884a7a6bc875e1b", "none", None])
def test_jin_findings_retain_the_supplied_receipt(landing, receipt):
    ports, team = landing
    assert notices.finding_receipt(ports, team, SimpleNamespace(what="broken", receipt=receipt)) == ({"result_id": receipt} if receipt not in ("none", None) else {})
