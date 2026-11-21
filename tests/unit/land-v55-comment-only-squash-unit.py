"""Unit contracts for comment detection's v5.4 diff and v5.5 squash classification."""
import importlib
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")
cl = setup.load_entry("cl_v55_comment_squash_unit")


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


@pytest.mark.parametrize("cfg, path, before, after, expected", [
    pytest.param({}, "roles/zone-v55.md", "old\n", "new\n", False, id="default-roles"),
    pytest.param({}, "docs/design/SPEC-x.md", "old\n", "new\n", True, id="spec"),
    pytest.param({}, "rules/global.md", "old\n", "new\n", True, id="rules"),
    pytest.param({}, "README.md", "old\n", "new\n", True, id="readme"),
    pytest.param({}, "roles/render.py", "x = 1  # old\n", "x = 1  # new\n", True, id="code-comment"),
    pytest.param({"code_read_docs": ["prompts/"]}, "prompts/a.md", "old\n", "new\n", False, id="configured-prefix"),
    pytest.param({"code_read_docs": ["prompts/"]}, "roles/zone-v55.md", "old\n", "new\n", True, id="replaced-default"),
])
def test_squash_comment_only_classification(monkeypatch, cfg, path, before, after, expected):
    team = SimpleNamespace(repo="/t", c=lambda key, default: cfg.get(key, default))
    git = set_diff(monkeypatch, path, before, after)
    assert cl.comment_only_squash(team, "C") is expected
    git.assert_called_once_with("/t", "diff", "--raw", "-z", "--no-renames", "--no-abbrev", "C^", "C", check=False)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
