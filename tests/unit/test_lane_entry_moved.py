"""lane_entry_moved reads each member's branch head from its work-order record and reports the moved ones."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from lane_entry_moved import lane_entry_moved

RECORDS = {"one": {"branch": "wo/A/one"}, "same": {"branch": "wo/A/same"}, "none": {}}
TEAM = SimpleNamespace(repo=Path("/repo"), wo=RECORDS.__getitem__)


def test_moved_members_in_order_with_head_then_queued_tip():
    heads = {"wo/A/one": "new-one", "wo/A/same": "tip-same"}
    calls = []

    def branch_head(repo, branch):
        calls.append((repo, branch))
        return heads.get(branch) if branch else None

    assert lane_entry_moved(TEAM, [("one", "old-one"), ("same", "tip-same"), ("none", "tip-none")],
                            branch_head) == [("one", "new-one", "old-one")]
    assert calls == [(Path("/repo"), "wo/A/one"), (Path("/repo"), "wo/A/same"), (Path("/repo"), None)]


def test_no_member_moved_gives_empty_list():
    assert lane_entry_moved(TEAM, [("one", "tip")], lambda repo, branch: "tip") == []
