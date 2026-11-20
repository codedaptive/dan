"""Unit contracts for comment detection's v5.4 diff and v5.5 squash classification."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")
ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_comment_squash_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def set_diff(monkeypatch, path, before, after):
    raw = f":100644 100644 aa bb M\0{path}\0"
    def git(tree, *args, **kwargs):
        return SimpleNamespace(returncode=0, stdout=raw if args[:3] == ("diff", "--raw", "-z") else "")
    fake_git = Mock(side_effect=git)
    monkeypatch.setattr(cl, "git", fake_git)
    monkeypatch.setattr(cl, "_blob", lambda tree, sha: {"aa": before, "bb": after}[sha])
    return fake_git


def test_v54_three_argument_diff_defaults_to_head(monkeypatch):
    git = set_diff(monkeypatch, "src/a.py", "x = 1 # old\n", "x = 1 # new\n")
    assert cl.comment_only("/t", "B", (".md",)) is True
    git.assert_called_once_with("/t", "diff", "--raw", "-z", "--no-renames", "--no-abbrev", "B", "HEAD", check=False)


def test_squash_default_roles_docs_are_code_and_diff_parent(monkeypatch):
    cfg = {}
    team = SimpleNamespace(repo="/t", c=lambda key, default: cfg.get(key, default))
    git = set_diff(monkeypatch, "roles/zone-v55.md", "old\n", "new\n")
    result = cl.comment_only_squash(team, "C")
    git.assert_called_once_with("/t", "diff", "--raw", "-z", "--no-renames", "--no-abbrev", "C^", "C", check=False)
    assert result is False


@pytest.mark.parametrize("path", ["docs/design/SPEC-x.md", "rules/global.md", "README.md"])
def test_squash_default_other_docs_are_comment_only(monkeypatch, path):
    cfg = {}
    team = SimpleNamespace(repo="/t", c=lambda key, default: cfg.get(key, default))
    set_diff(monkeypatch, path, "old\n", "new\n")
    assert cl.comment_only_squash(team, "C") is True


def test_squash_comment_only_code_under_prefix_is_comment_only(monkeypatch):
    cfg = {}
    team = SimpleNamespace(repo="/t", c=lambda key, default: cfg.get(key, default))
    set_diff(monkeypatch, "roles/render.py", "x = 1  # old\n", "x = 1  # new\n")
    assert cl.comment_only_squash(team, "C") is True


def test_squash_configured_prefix_docs_are_code(monkeypatch):
    cfg = {"code_read_docs": ["prompts/"]}
    team = SimpleNamespace(repo="/t", c=lambda key, default: cfg.get(key, default))
    set_diff(monkeypatch, "prompts/a.md", "old\n", "new\n")
    assert cl.comment_only_squash(team, "C") is False


def test_squash_configured_prefix_replaces_roles_default(monkeypatch):
    cfg = {"code_read_docs": ["prompts/"]}
    team = SimpleNamespace(repo="/t", c=lambda key, default: cfg.get(key, default))
    set_diff(monkeypatch, "roles/zone-v55.md", "old\n", "new\n")
    assert cl.comment_only_squash(team, "C") is True


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
