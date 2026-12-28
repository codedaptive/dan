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
    pytest.param("/t/zwt/requests/agent-x/a", None, "/t/zwt/requests/agent-x", id="agent-request-tree"),
    pytest.param("/t/zwt/requests", None, None, id="bare-agent-requests"),
    pytest.param("/t/zwt/requests/agent-x/a", "hooks", None, id="agent-request-has-no-lane"),
])
def test_tree_top(path, lane, expected):
    assert tree_top(Path(path), Path("/t"), lane) == (Path(expected) if expected is not None else None)
