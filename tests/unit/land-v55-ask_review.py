"""Review requests are informative and never block publication."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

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


def test_request_per_owner_with_commands(team):
    cl.ask_review(team, {"change_id": "fullchange", "zone": "app"}, "main", "commit123")
    assert team.notify.call_count == 2
    for call, owner in zip(team.notify.call_args_list, ["Alice", "Bob"]):
        recipient, kind, text = call.args
        assert (recipient, kind) == (owner, "REQUEST")
        assert call.kwargs == {"fresh": True}
        for value in ("fullchange", "app", "main", "commit123",
                      f"git -C {team.repo} diff commit123^ commit123",
                      "codeteam-land team.toml layers --change fullchange",
                      "codeteam-land team.toml findings fullchange",
                      "codeteam-land team.toml queue",
                      "codeteam-land team.toml finding fullchange --zone app --where <file:line> --severity 1|2|3 "
                      "--kind <kind> --what <text> [--belongs <where>]",
                      "codeteam-land team.toml finding fullchange --same-as <fid>",
                      "codeteam-land team.toml reviewed fullchange"):
            assert value in text


@pytest.mark.parametrize(("record", "diff"), [
    ({"change_id": "fullchange", "zone": "app", "review_commit": "RC"}, "RC^ RC"),
    ({"change_id": "fullchange", "zone": "app"}, "TGT^ TGT"),
], ids=["member-review-commit", "legacy-target"])
def test_review_request_exact_text(team, record, diff):
    cl.ask_review(team, record, "main", "TGT")
    expected = (f"REVIEW fullchange | zone app | on main at TGT. Read it: git -C {team.repo} diff {diff}; "
                "codeteam-land team.toml layers --change fullchange; codeteam-land team.toml findings fullchange. "
                "What is about to land: codeteam-land team.toml queue. "
                "File each finding: codeteam-land team.toml finding fullchange --zone app --where <file:line> "
                "--severity 1|2|3 --kind <kind> --what <text> [--belongs <where>], or agree with one already "
                "filed: codeteam-land team.toml finding fullchange --same-as <fid>. Done: codeteam-land "
                "team.toml reviewed fullchange. Nothing waits for this review.")
    assert team.notify.call_args_list == [
        call("Alice", "REQUEST", expected, fresh=True), call("Bob", "REQUEST", expected, fresh=True),
    ]


def test_no_owners_means_no_notification(team, monkeypatch):
    monkeypatch.setattr(cl, "owners", lambda team: [])
    cl.ask_review(team, {"change_id": "c", "zone": "app"}, "main", "target")
    team.notify.assert_not_called()


def test_disabled_means_no_notification(team, monkeypatch):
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
