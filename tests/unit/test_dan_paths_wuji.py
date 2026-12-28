# codechi:test zut
from dan.paths.wuji import GIT


def test_git_is_bare_name():
    assert GIT == "git"
