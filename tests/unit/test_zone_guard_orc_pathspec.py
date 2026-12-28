# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.hooks.zone_guard.orc_pathspec import orc_pathspec


@pytest.mark.parametrize("arg,cwd,expected", [
    pytest.param("/tm*", "/w/repo", "/", id="absolute-first-component-glob"),
    pytest.param("crates/*", "/w/repo", "/w/repo/crates", id="relative-component-glob"),
])
def test_orc_pathspec(arg, cwd, expected):
    ctx = SimpleNamespace(ports=SimpleNamespace(files=SimpleNamespace(realpath=lambda path: path)),
                          expand=lambda path: path)
    assert orc_pathspec(ctx, arg, cwd) == expected
