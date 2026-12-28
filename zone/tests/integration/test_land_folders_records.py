# codechi:test zit
"""Exercise G6 and G8 with an in-memory command table and team."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.records import evidence, notices
from dan.model.errors import JjError
from dan.testing.landing_folders import exit_code, folder_case, publish_heads_case, remote_refs
from dan.testing.landing_jobs import isolate


@pytest.fixture
def landing():
    ports = folder_case(out=Mock(return_value="tip"),
                        landing_members=lambda row: row["members"],
                        team_env=lambda team, mode: {"MODE": mode},
                        find_tool=lambda name: (name, ()))
    team = RequestTeam(ports)
    team.integration = "staging"
    team.m = {"land": {"jin": 2}}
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
        assert capsys.readouterr().err == "G6 land stopped: ccwuji refused evidence approval on abc: refused\n"
    else:
        assert exc.value is error


def test_finish_checks_heads(tmp_path, monkeypatch):
    c = publish_heads_case(tmp_path, monkeypatch, Path(__file__).resolve().parents[3] / "bin")
    row = {"g7_tested": c.commit, "result_ids": []}
    assert exit_code(evidence.wuji_published, c.ports, c.team, row, "verdict") == c.commit
    assert remote_refs(c) == {"refs/heads/main": c.commit}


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
    isolate(monkeypatch, evidence, 'out')


@pytest.mark.parametrize("receipt", ["2884a7a6bc875e1b", "none", None])
def test_jin_findings_retain_the_supplied_receipt(landing, receipt):
    ports, team = landing
    assert notices.finding_receipt(ports, team, SimpleNamespace(what="broken", receipt=receipt)) == ({"result_id": receipt} if receipt not in ("none", None) else {})
