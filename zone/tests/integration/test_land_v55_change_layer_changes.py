"""`layers --change` with the real `manifest_at` and `layer_violations` working together (only git, out and the
published change are faked), and `manifest_at`'s real `die` on a real git commit holding invalid TOML. This is
integration, not unit, because code that is not pure runs for real; the test's own git calls carry timeouts, the
product's git has none."""
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)

loader = importlib.machinery.SourceFileLoader("cl_change_layers_zit", str(ROOT / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, {"SSH_AUTH_SOCK": "/tmp/agent.sock"}), patch.object(
    subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)
):
    loader.exec_module(cl)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    queue = tmp_path / "queue"
    queue.mkdir()
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(queue))
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("HOME", str(home))


def test_order_comes_from_commit_manifest_not_disk(monkeypatch):
    team = SimpleNamespace(repo=Path("/r"), manifest=Path("/r/teams/t.toml"),
                           m={"layers": {"order": ["disk"]}})
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchange", "commit": "commit123456"}))
    monkeypatch.setattr(cl, "out", Mock(return_value=""))
    texts = {
        "commit123456:teams/t.toml": '[layers]\norder = ["libs/", "apps"]\n',
        "commit123456^:teams/t.toml": '[layers]\norder = ["old"]\n',
    }
    git = Mock(side_effect=lambda repo, action, ref, check: SimpleNamespace(stdout=texts[ref], returncode=0))
    monkeypatch.setattr(cl, "git", git)

    order, commit, label, violations = cl.change_layer_changes(team, "full")

    assert order == ["libs", "apps"]
    assert order != ["disk"]
    assert commit == "commit123456"
    assert label == "commit123456 (new since commit1234^, change fullchange)"
    assert violations == []
    assert git.call_args_list == [
        ((Path("/r"), "show", "commit123456:teams/t.toml"), {"check": False}),
        ((Path("/r"), "show", "commit123456^:teams/t.toml"), {"check": False}),
    ]


@pytest.fixture
def missing_parent_manifest(monkeypatch):
    team = SimpleNamespace(repo=Path("/r"), manifest=Path("/r/teams/t.toml"),
                           m={"layers": {"order": ["libs", "apps"]}})
    trees = {"c1": "libs/a/Cargo.toml", "c1^": "libs/a/Cargo.toml"}
    texts = {
        "c1:teams/t.toml": ('[layers]\norder = ["libs", "apps"]\n', 0),
        "c1^:teams/t.toml": ("", 128),
        "c1:libs/a/Cargo.toml": ('[dependencies]\nb = { path = "../../apps/b" }\n', 0),
        "c1^:libs/a/Cargo.toml": ('[dependencies]\nb = { path = "../../apps/b" }\n', 0),
    }

    def fake_out(repo, action, recursive, names_only, ref):
        assert (repo, action, recursive, names_only) == (Path("/r"), "ls-tree", "-r", "--name-only")
        return trees[ref]

    def fake_git(repo, action, ref, check):
        assert (repo, action, check) == (Path("/r"), "show", False)
        text, returncode = texts[ref]
        return SimpleNamespace(stdout=text, returncode=returncode)

    monkeypatch.setattr(cl, "out", fake_out)
    monkeypatch.setattr(cl, "git", fake_git)
    return team


def test_missing_parent_manifest_makes_commit_violation_new(missing_parent_manifest, monkeypatch):
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchange", "commit": "c1"}))

    assert cl.change_layer_changes(missing_parent_manifest, "full") == (
        ["libs", "apps"], "c1", "c1 (new since c1^, change fullchange)",
        [{"from": "libs/a", "from_layer": "libs", "to": "apps/b", "to_layer": "apps",
          "manifest": "libs/a/Cargo.toml:2"}],
    )


def test_empty_manifest_has_no_order_or_violations(missing_parent_manifest):
    assert cl.layer_violations(missing_parent_manifest, "c1", {}) == ([], [])


def test_invalid_committed_manifest_reports_exact_diagnostic_and_exit(tmp_path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = dict(os.environ, GIT_AUTHOR_NAME="Test Author", GIT_AUTHOR_EMAIL="author@example.invalid",
               GIT_COMMITTER_NAME="Test Committer", GIT_COMMITTER_EMAIL="committer@example.invalid")
    subprocess.run(["git", "init"], cwd=repo, env=env, check=True, timeout=60, capture_output=True, text=True)
    manifest = repo / "teams" / "t.toml"
    manifest.parent.mkdir()
    manifest.write_text("[layers\n")
    subprocess.run(["git", "add", "teams/t.toml"], cwd=repo, env=env, check=True, timeout=60, capture_output=True, text=True)
    subprocess.run(["git", "commit", "-m", "invalid manifest"], cwd=repo, env=env, check=True, timeout=60, capture_output=True, text=True)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, env=env, check=True, timeout=60, capture_output=True, text=True).stdout.strip()
    team = SimpleNamespace(repo=repo, manifest=manifest, m={})

    with pytest.raises(SystemExit) as excinfo:
        cl.manifest_at(team, sha)

    assert excinfo.value.code == 5
    assert capsys.readouterr().err == (
        f"{sha}:teams/t.toml: not valid TOML: Expected ']' at the end of a table declaration (at line 1, column 8)\n"
    )
