# codechi:test zut

import pytest

from dan.hooks.zone_guard import orc_stash_words


@pytest.mark.parametrize("rest, expected", [
    ([], ("", [])),
    (["--", "x", "-y"], ("", ["x", "-y"])),
    (["push", "-m", "message", "a", "--", "b", "-x"], ("push", ["a", "b", "-x"])),
    (["--message", "msg", "push", "--pathspec-from-file", "names", "x"], ("push", ["x"])),
    (["save", "message", "--", "x"], ("save", [])),
])
def test_stash_action_and_paths(rest, expected):
    assert orc_stash_words.orc_stash_words(rest) == expected
