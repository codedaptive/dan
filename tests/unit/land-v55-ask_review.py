"""Review requests are informative and never block publication."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_ask_review", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.setattr(cl, "ra", lambda team: {"enabled": True})
    monkeypatch.setattr(cl, "owners", lambda team: ["Alice", "Bob"])
    monkeypatch.setattr(cl, "now", lambda: "now")
    return SimpleNamespace(repo=tmp_path / "repo", manifest="team.toml", notify=Mock(), log=Mock())


@pytest.mark.parametrize(("record", "diff"), [
    ({"change_id": "fullchange", "zone": "app", "review_commit": "RC"}, "RC^ RC"),
    ({"change_id": "fullchange", "zone": "app"}, "TGT^ TGT"),
], ids=["member-review-commit", "legacy-target"])
def test_review_request_header_commands_and_nonblocking_instruction(team, record, diff):
    cl.ask_review(team, record, "main", "TGT")
    calls = team.notify.call_args_list
    assert [(call.args[0], call.args[1]) for call in calls] == [("Alice", "REQUEST"), ("Bob", "REQUEST")]
    tokens = ["REVIEW fullchange | zone app | on main at TGT", "Nothing waits for this review.",
              f"git -C {team.repo} diff {diff}", "codeteam-land team.toml layers --change fullchange",
              "codeteam-land team.toml findings fullchange",
              "codeteam-land team.toml finding fullchange --zone app --where <file:line> --severity 1|2|3 --kind <kind> --what <text> [--belongs <where>]",
              "codeteam-land team.toml finding fullchange --same-as <fid>",
              "codeteam-land team.toml reviewed fullchange"]
    for call in calls:
        for token in tokens:
            assert token in call.args[2]


@pytest.mark.parametrize("case", ["no-owners", "disabled"])
def test_no_review_notification(team, monkeypatch, case):
    if case == "no-owners":
        monkeypatch.setattr(cl, "owners", lambda team: [])
    else:
        monkeypatch.setattr(cl, "ra", lambda team: {"enabled": False})
    cl.ask_review(team, {"change_id": "c", "zone": "app"}, "main", "target")
    team.notify.assert_not_called()


def test_notify_failure_is_reported_and_logged(team, capsys):
    team.notify.side_effect = OSError("mail down")
    cl.ask_review(team, {"change_id": "c", "zone": "app"}, "main", "target")
    assert capsys.readouterr().err == "ask for review of c not sent: mail down\n"
    team.log.assert_called_once_with({"time": "now", "change_id": "c",
                                      "result": "review ask not sent", "error": "mail down"})


def test_missing_cfg_and_log_does_not_raise(capsys, monkeypatch):
    monkeypatch.setattr(cl, "ra", lambda team: team.cfg)
    cl.ask_review(SimpleNamespace(), {"change_id": "c", "zone": "app"}, "main", "target")
    assert "ask for review of c not sent:" in capsys.readouterr().err


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
