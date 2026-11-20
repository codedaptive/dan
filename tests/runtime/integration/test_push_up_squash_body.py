import importlib.machinery
import importlib.util
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def codeteam(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "path", list(sys.path))
    sys.path[:] = [p for p in sys.path if Path(p).name not in {"share", "claude-hooks"}]
    monkeypatch.delitem(sys.modules, "lane_walls", raising=False)
    monkeypatch.setenv("SSH_AUTH_SOCK", "")
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader("codeteam_squash_body_test", str(ROOT / "bin" / "codeteam"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    monkeypatch.setattr(module, "TOOL_DIR", tmp_path)
    yield module
    sys.modules.pop("lane_walls", None)


@pytest.fixture
def fake_git(codeteam, monkeypatch):
    commits = [
        ("fedcba9876543210fedcba9876543210fedcba98", "Fix push range"),
        ("1234567890abcdef1234567890abcdef12345678", "Add the walls check"),
    ]

    def out(repo, *args):
        if args[:2] == ("rev-list", "--count"):
            return "2"
        if args[0] == "log":
            fmt = next(arg.removeprefix("--format=") for arg in args if arg.startswith("--format="))
            ordered = reversed(commits) if "--reverse" in args else iter(commits)
            return "\n".join(
                fmt.replace("%H", sha).replace("%h", sha[:7]).replace("%s", subject)
                for sha, subject in ordered
            )
        raise AssertionError(f"unexpected git command: {args}")

    monkeypatch.setattr(codeteam, "out", out)


def test_originals_returns_oldest_subjects_without_ids(codeteam, fake_git, tmp_path):
    assert codeteam.originals(tmp_path, "exchange..HEAD") == "Add the walls check\nFix push range"


def test_push_up_squash_body_lists_only_original_subjects(codeteam, fake_git, monkeypatch, tmp_path):
    monkeypatch.setattr(codeteam, "refuse_if_landing", lambda *args: None)
    monkeypatch.setattr(codeteam, "load_team", lambda *args, **kwargs: {"lanes": {"cli": {}}})
    monkeypatch.setattr(codeteam, "lane_worktree", lambda *args: tmp_path)
    monkeypatch.setattr(codeteam, "require_clean", lambda *args: None)
    monkeypatch.setattr(codeteam, "changed_paths", lambda *args: [])
    monkeypatch.setattr(codeteam, "walls_refusals", lambda *args, **kwargs: [])
    monkeypatch.setattr(codeteam, "push_range", lambda *args: "exchange..HEAD")
    monkeypatch.setattr(codeteam, "carried_trailers", lambda *args: ["Port-tests: none"])
    messages = []

    def squash_onto(team, worktree, target, message):
        messages.append(message)
        return None

    monkeypatch.setattr(codeteam, "squash_onto", squash_onto)
    team = SimpleNamespace(m={}, target="exchange", lab=False, manifest=tmp_path / "team.toml",
                           team_file=tmp_path / "team.json", cmd=lambda verb: verb)
    args = SimpleNamespace(lane="cli", feature="walls", message="Push walls", untested=None)
    with pytest.raises(SystemExit, match="exchange has moved since your last pull-down"):
        codeteam.cmd_push_up(team, args)

    body = messages[0].split("Squashes:\n", 1)[1].split("\n\n", 1)[0]
    assert body.splitlines() == ["Add the walls check", "Fix push range"]
    assert "1234567890abcdef1234567890abcdef12345678" not in body
    assert "fedcba9876543210fedcba9876543210fedcba98" not in body
    assert "1234567" not in body
    assert "fedcba9" not in body
    assert re.search(r"[0-9a-fA-F]{7,}", body) is None
