# codechi:test zut
"""Review requests are informative and never block publication."""

from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.review.publications as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def team(ports, tmp_path, monkeypatch):
    monkeypatch.setattr(subject, "ra", lambda team: {"enabled": True})
    monkeypatch.setattr(subject, "owners", lambda team: ["Alice", "Bob"])
    monkeypatch.setattr(ports, "now", lambda: "now")
    return SimpleNamespace(m={},
        repo=tmp_path / "repo", manifest="team.toml", notify=Mock(), log=Mock(), c=lambda key, default: default
    )


@pytest.mark.parametrize(
    ("record", "diff"),
    [
        ({"change_id": "fullchange", "zone": "app", "review_commit": "RC"}, "RC^ RC"),
        ({"change_id": "fullchange", "zone": "app"}, "TGT^ TGT"),
    ],
    ids=["member-review-commit", "legacy-target"],
)
def test_review_request_header_commands_and_nonblocking_instruction(ports, team, record, diff):
    subject.ask_review(ports, team, record, "main", "TGT")
    calls = team.notify.call_args_list
    assert [(call.args[0], call.args[1]) for call in calls] == [("Alice", "REQUEST"), ("Bob", "REQUEST")]
    tokens = [
        "REVIEW fullchange | zone app | on main at TGT",
        "Nothing waits for this review.",
        f"git -C {team.repo} diff {diff}",
        "codeteam-land team.toml layers --change fullchange",
        "codeteam-land team.toml findings fullchange",
        "codeteam-land team.toml finding fullchange --zone app --where <file:line> --severity 1|2|3 --kind <kind> --what <text> [--belongs <where>]",
        "codeteam-land team.toml finding fullchange --same-as <fid>",
        "codeteam-land team.toml reviewed fullchange",
    ]
    for call in calls:
        for token in tokens:
            assert token in call.args[2]


@pytest.mark.parametrize("case", ["no-owners", "disabled"])
def test_no_review_notification(ports, team, monkeypatch, case):
    if case == "no-owners":
        monkeypatch.setattr(subject, "owners", lambda team: [])
    else:
        monkeypatch.setattr(subject, "ra", lambda team: {"enabled": False})
    subject.ask_review(ports, team, {"change_id": "c", "zone": "app"}, "main", "target")
    team.notify.assert_not_called()


def test_notify_failure_is_reported_and_logged(ports, team, capsys):
    team.notify.side_effect = OSError("mail down")
    subject.ask_review(ports, team, {"change_id": "c", "zone": "app"}, "main", "target")
    assert capsys.readouterr().err == "ask for review of c not sent: mail down\n"
    team.log.assert_called_once_with(
        {"time": "now", "change_id": "c", "result": "review ask not sent", "error": "mail down"}
    )


def test_missing_cfg_and_log_does_not_raise(ports, capsys, monkeypatch):
    monkeypatch.setattr(subject, "ra", lambda team: team.cfg)
    subject.ask_review(ports, SimpleNamespace(), {"change_id": "c", "zone": "app"}, "main", "target")
    assert "ask for review of c not sent:" in capsys.readouterr().err


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'now')
