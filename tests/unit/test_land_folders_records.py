"""Exercise G6 and G8 with an in-memory command table and team."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeReceiptJin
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
    ports.receipts = FakeReceiptJin(ports.clock, {"docs":Check((), bool)})
    team = RequestTeam(ports)
    team.integration = "staging"
    team.m = {"land": {"root_files": ["jin.toml"]}}
    return ports, team


def test_integration_proven_reads_tip_once(landing):
    ports, team = landing
    row = {"position": "before"}

    failed = ports.receipts.run_checks(team.repo)["checks"][0]
    tip = ports.receipts.commit(team.repo)
    ports.out.return_value = tip
    evidence.integration_proven(ports, team, row, team.repo)
    evidence.integration_proven(ports, team, row, team.repo)
    assert row["g8"] == {"commit": tip, "exit": 1, "checks": [
        {"check":"docs","verdict":"failed","kind":"command","level":"unit","receipt":failed["receipt"]}]}
    ports.out.assert_called_once_with(team.repo, "rev-parse", "refs/heads/staging")
    assert ports.receipts.invocations == [(str(team.repo), ["proven",tip,"--json"], {"MODE":"integration"}, None)]


@pytest.mark.parametrize("output", [b"{}", b"null", b"not json", b""])
def test_proven_records_invalid_answer(landing, output):
    ports, team = landing
    ports.receipts.capture_error = Result(2, output, b"bad\n command")
    assert evidence.ccjin_proven(ports, team, "tip", team.repo) == {
        "commit": "tip", "exit": 2, "error": "ccjin proven tip --json answered: " + (output.decode() or "bad command")}


def test_no_ccjin(landing):
    ports, team = landing
    ports.find_tool = lambda name: (None, ("PATH", "/bin"))
    assert evidence.ccjin_proven(ports, team, "tip", team.repo) == {
        "commit": "tip", "exit": None, "error": "ccjin is not on PATH nor in /bin"}
    team.m.clear()
    row = {}
    evidence.integration_proven(ports, team, row, team.repo)
    assert row == {}
    ports.out.assert_not_called()


@pytest.mark.parametrize("comments,passed,same,members,jin,expected", [
    (False, False, False, [], True, None),
    (True, True, True, [{}], True, "comments-only"),
    (False, True, True, [{"no_build": True}], True, "comments-only"),
    (False, True, True, [{"no_build": True}, {}], True, "g7-no-new-failure"),
    (False, True, False, [{}], True, "ccjin-proven"),
    (False, True, False, [{}], False, "g7-passed"),
])
def test_publish_evidence(landing, comments, passed, same, members, jin, expected):
    ports, team = landing
    if not jin:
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
        assert capsys.readouterr().err == "G6 land stopped: ccwuji refused evidence approval on abc: refused\n"
    else:
        assert exc.value is error


@pytest.mark.parametrize("origin", ["other", "", "tip"])
def test_finish_checks_origin(landing, origin, capsys):
    ports, team = landing
    ports.git = Mock(return_value=SimpleNamespace(stdout=origin, returncode=0))
    row = {"g7_tested": "old", "g7_receipts": {"commit": "tip"}}
    if origin == "other":
        with pytest.raises(SystemExit) as exc:
            evidence.wuji_published(ports, team, row, "verdict")
        assert exc.value.code == 3
    else:
        assert evidence.wuji_published(ports, team, row, "verdict") == "tip"
        assert ("not read" in capsys.readouterr().err) == (not origin)
    assert ports.git.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"


def test_ready_to_builder(landing):
    _, team = landing
    team.notify = Mock()
    notices.ready_to_builder(team, "api", "c", "tip")
    team.notify.assert_not_called()
    team.m["assistants"] = [{"name": "builder", "agent": "integration-builder"}]
    notices.ready_to_builder(team, "api", "c", "tip")
    team.notify.assert_called_once_with("builder", "READY", "approved c from zone/api at tip: it waits to land")


def test_finding_requires_receipt_only_on_jin_team(landing):
    ports, team = landing
    args = SimpleNamespace(what="Reason: code-wrong")
    with pytest.raises(SystemExit) as exc:
        notices.finding_receipt(ports, team, args)
    assert exc.value.code == 5
    args.receipt = "none"
    assert notices.finding_receipt(ports, team, args) == {"receipt": "none"}
    team.m.clear()
    assert notices.finding_receipt(ports, team, args) == {}


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, evidence, 'git', 'out', 'team_env')


@pytest.mark.parametrize("receipt", ["2884a7a6bc875e1b", "none", None])
def test_jin_findings_retain_the_supplied_receipt(landing, receipt):
    ports, team = landing
    assert notices.finding_receipt(ports, team, SimpleNamespace(what="broken", receipt=receipt)) == {"receipt": receipt}
