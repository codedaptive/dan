# codechi:test zut
import posixpath

import pytest

from dan.hooks.words.git_folder import git_folder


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
