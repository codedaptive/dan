"""Tests for missing sparse paths."""

import pytest


@pytest.mark.parametrize("paths,have,expected", [
    (["b", "a", "c"], set(), ("b", "a", "c")),
    (["  scripts  "], set(), ("scripts",)),
    (["docs/"], set(), ("docs",)),
    (["src", " docs/ ", "keep"], {"src", "docs"}, ("keep",)),
    ([], set(), ()),
], ids=["order", "spaces", "trailing-slash", "present", "empty"])
def test_missing_paths(load_share, paths, have, expected):
    result = load_share("codeteam_jj_missing_paths.py").missing_paths(paths, have)
    assert isinstance(result, tuple)
    assert result == expected
