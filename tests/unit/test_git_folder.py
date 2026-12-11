import importlib.util
import posixpath
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("git_folder", ROOT / "share" / "claude-hooks" / "git_folder.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
git_folder = module.git_folder


def resolve(path, cwd):
    return posixpath.normpath(posixpath.join(cwd, path))


@pytest.mark.parametrize("words, expected", [
    (["git", "-C", "repo", "commit"], "/work/repo"),
    (["git", "-C", "one", "-C", "../two", "commit"], "/work/two"),
    (["/usr/bin/git", "-C", "repo", "commit"], "/work/repo"),
    (["other", "-C", "repo"], "/work"),
    (["git", "commit"], "/work"),
    ([], "/work"),
    (["git", "status", "-C", "repo"], "/work"),
    (["git", "-C", "$NOPE", "commit"], "$NOPE"),
    (["git", "-C", "$NOPE/..", "commit"], "$NOPE/.."),
    (["git", "-C", "`pwd`", "-C", "/abs", "commit"], "`pwd`"),
])
def test_git_folder(words, expected):
    assert git_folder(words, "/work", resolve) == expected


@pytest.mark.parametrize("words, expected", [
    (["git", "-C", "/abs", "commit"], "$NOPE"),
    (["git", "commit"], "$NOPE"),
])
def test_git_folder_in_unknown_folder(words, expected):
    assert git_folder(words, "$NOPE", resolve) == expected
