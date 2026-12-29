# codechi:test zut
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("team_root", "expected"),
    [
        (Path("/teams/alpha"), Path("/teams/alpha/ccwko/store")),
        ("/teams/alpha", Path("/teams/alpha/ccwko/store")),
        (Path("teams/beta"), Path("teams/beta/ccwko/store")),
        ("teams/beta", Path("teams/beta/ccwko/store")),
    ],
    ids=["absolute-path", "absolute-str", "relative-path", "relative-str"],
)
def test_ccwko_store(team_root, expected):
    from dan.paths.ccwko_store import ccwko_store

    result = ccwko_store(team_root)
    assert result == expected
    assert isinstance(result, Path)
