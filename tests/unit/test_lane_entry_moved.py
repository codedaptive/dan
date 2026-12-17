# codechi:test zut
"""lane_entry_moved reads each member's branch head from its work-order record and reports the moved ones."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.integration.lane_entry_moved import lane_entry_moved

RECORDS = {"one": {"branch": "wo/A/one"}, "same": {"branch": "wo/A/same"}, "none": {}}
TEAM = SimpleNamespace(repo=Path("/repo"), wo=RECORDS.__getitem__)


@pytest.mark.parametrize("members, heads, expected, expected_calls", [
    ([("one", "old-one"), ("same", "tip-same"), ("none", "tip-none")],
     {"wo/A/one": "new-one", "wo/A/same": "tip-same"}, [("one", "new-one", "old-one")],
     [(Path("/repo"), "wo/A/one"), (Path("/repo"), "wo/A/same"), (Path("/repo"), None)]),
    ([("one", "tip")], {"wo/A/one": "tip"}, [], None),
], ids=["moved", "unchanged"])
def test_lane_entry_moved(members, heads, expected, expected_calls):
    calls = []

    def branch_head(repo, branch):
        calls.append((repo, branch))
        return heads.get(branch) if branch else None

    assert lane_entry_moved(TEAM, members, branch_head) == expected
    if expected_calls is not None:
        assert calls == expected_calls
