from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("branch,head,is_ancestor,expected", [
    pytest.param("", "base", True, True, id="detached-at-base"),
    pytest.param("", "ancestor", True, True, id="detached-at-ancestor"),
    pytest.param("", "other", False, False, id="detached-off-base"),
    pytest.param("other-branch", "base", True, False, id="other-branch-at-base"),
])
def test_detached_on_base(runtime_codeteam, monkeypatch, branch, head, is_ancestor, expected):
    repo = Path("/fixture/repo")
    team = SimpleNamespace(repo=repo, base="main")
    commits = {"HEAD": head, "refs/heads/main": "base"}

    def git(path, *args, check=True):
        assert path == repo
        if args[0] == "rev-parse":
            refs = [arg.removesuffix("^{commit}") for arg in args[1:] if not arg.startswith("-")]
            assert len(refs) == 1 and refs[0] in commits
            return SimpleNamespace(returncode=0, stdout=commits[refs[0]] + "\n", stderr="")
        assert args[:2] == ("merge-base", "--is-ancestor")
        assert len(args) == 4
        assert commits.get(args[2], args[2]) == head
        assert commits.get(args[3], args[3]) == "base"
        return SimpleNamespace(returncode=0 if is_ancestor else 1, stdout="", stderr="")

    monkeypatch.setattr(runtime_codeteam, "git", git)
    monkeypatch.setattr(runtime_codeteam, "head_branch", lambda path: branch)
    assert runtime_codeteam.detached_on_base(team) is expected
