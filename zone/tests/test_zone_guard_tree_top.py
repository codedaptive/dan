# codechi:test zut
from pathlib import Path

import pytest

from dan.hooks.zone_guard.tree_top import tree_top


@pytest.mark.parametrize("path,lane,expected", [
    ("/t/zwt/hooks/a/b", None, "/t/zwt/hooks"),
    ("/t/wo/hooks/req/a", None, "/t/wo/hooks/req"),
    ("/t/workcrews/hooks/repo-hooks/a", None, "/t/workcrews/hooks/repo-hooks"),
    ("/t/workcrews/hooks/ledger/a", None, None),
    ("/t/workcrews/hooks/repo-other/a", None, None),
    ("/t/zwt/other/a", "hooks", None),
    ("/elsewhere/x", None, None),
    ("/t/zwt", None, None),
])
def test_tree_top(path, lane, expected):
    assert tree_top(Path(path), Path("/t"), lane) == (Path(expected) if expected is not None else None)
