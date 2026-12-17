# codechi:test zit
"""Git root detection from file and directory markers."""
import pytest

from dan.hooks.session import Session
from dan.hooks.words.git_top import git_top
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("cwd,markers,expected", [
    ("repo", ["repo"], "repo"),
    ("repo/docs/nested", ["repo"], "repo"),
    ("repo/nested/docs", ["repo", "repo/nested"], "repo/nested"),
    ("repo/docs", ["repo"], "repo"),
    ("untracked/docs", [], "untracked/docs"),
])
def test_git_top(tmp_path, cwd, markers, expected):
    ctx = Session(**hook_inputs({}, cwd=str(tmp_path)))
    files = ctx.ports.files
    files.ensure_folder(tmp_path / cwd)
    for marker in markers:
        path = tmp_path / marker / ".git"
        if cwd == "repo/docs":
            files.write_text(path, "gitdir: elsewhere\n")
        else:
            files.ensure_folder(path)
    assert git_top(ctx, str(tmp_path / cwd)) == str(tmp_path / expected)
