"""share/codeteam_carried_homes_and_trailers.py (Orc #6811, D559): each open work order's branch and tree, and each
unlanded commit's Worktree trailer. Unit tests (rule 11): the trailer reader is a fake; nothing touches a repo."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_carried_homes_and_trailers import homes_and_trailers

H = {"wo": "r370", "tree": "/x/wo/orc/r370", "branch": "wo/orc/r370"}
T = {"wo": "agent", "tree": "/x/wo/tooling/agent-a321"}
LOST = {"wo": "lost"}
TRAILERS = {"/x/wo/orc/r370": {"h2": "wo/orc/r370"}, "/x/wo/tooling/agent-a321": {"t1": "wo/tooling/agent-a321"}}


def read(tree, landing):
    assert landing == "landing"
    return TRAILERS.get(tree, {})


def test_homes_are_the_branch_and_tree_each_record_names():
    homes, _ = homes_and_trailers([H, T, LOST], "landing", read)
    assert homes == {"r370": ["wo/orc/r370", "/x/wo/orc/r370"], "agent": ["/x/wo/tooling/agent-a321"], "lost": []}


def test_trailers_of_every_records_tree_are_merged():
    _, trailers = homes_and_trailers([H, T, LOST], "landing", read)
    assert trailers == {"h2": "wo/orc/r370", "t1": "wo/tooling/agent-a321"}


def test_a_record_without_a_tree_is_read_as_none():
    asked = []
    homes_and_trailers([LOST], "landing", lambda tree, landing: asked.append(tree) or {})
    assert asked == [None]
