import importlib.machinery
import importlib.util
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
    loader = importlib.machinery.SourceFileLoader("codeteam_promote_body_test", str(ROOT / "bin" / "codeteam"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    monkeypatch.setattr(module, "TOOL_DIR", tmp_path)
    yield module
    sys.modules.pop("lane_walls", None)


def test_promote_body_lists_short_ids_and_subjects_oldest_first(codeteam, monkeypatch, tmp_path):
    commits = [
        ("fedcba9876543210fedcba9876543210fedcba98", "Fix push range"),
        ("1234567890abcdef1234567890abcdef12345678", "Add the walls check"),
    ]

    def out(repo, *args):
        if args[0] == "rev-parse":
            return "fixed-integration-tip"
        if args[0] == "log":
            fmt = next(arg.removeprefix("--format=") for arg in args if arg.startswith("--format="))
            ordered = reversed(commits) if "--reverse" in args else iter(commits)
            return "\n".join(
                fmt.replace("%H", sha).replace("%h", sha[:7]).replace("%s", subject)
                for sha, subject in ordered
            )
        raise AssertionError(f"unexpected git command: {args}")

    monkeypatch.setattr(codeteam, "out", out)
    monkeypatch.setattr(codeteam, "refuse_if_landing", lambda *args: None)
    monkeypatch.setattr(codeteam, "load_team", lambda *args, **kwargs: {"features": {"f1": {"state": "integration"}}})
    monkeypatch.setattr(codeteam, "tier_worktree", lambda *args: tmp_path)
    monkeypatch.setattr(codeteam, "require_clean", lambda *args: None)
    monkeypatch.setattr(codeteam, "require_ready", lambda *args: None)
    messages = []

    def squash_onto(team, worktree, target, message):
        messages.append(message)
        return None

    monkeypatch.setattr(codeteam, "squash_onto", squash_onto)
    team = SimpleNamespace(m={}, integration="integration", base="develop", repo=tmp_path,
                           manifest=tmp_path / "team.toml", team_file=tmp_path / "team.json")
    with pytest.raises(SystemExit, match="develop has moved"):
        codeteam.cmd_promote(team, SimpleNamespace(message="Promote features"))

    assert messages[0].split("Promotes:\n", 1)[1].splitlines() == [
        "1234567 Add the walls check",
        "fedcba9 Fix push range",
    ]
