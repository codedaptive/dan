"""share/codeteam_carried_trailer_holder.py (Orc #6811, D559): which holder of a commit its Worktree trailer names.
Unit tests (rule 11): a pure function over orders and their branches and trees."""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_carried_order import Order
from codeteam_carried_trailer_holder import trailer_holder

CUT = datetime.fromisoformat("2026-11-17T09:00:00+00:00")
H = Order("r370", ["h1"], CUT)
T = Order("agent", ["h1"], CUT)
HOMES = {"r370": ["wo/orc/r370", "/x/wo/orc/r370"], "agent": ["wo/tooling/agent-a321", "/x/wo/tooling/agent-a321"]}


def test_the_branch_names_its_holder():
    assert trailer_holder([H, T], HOMES, "wo/orc/r370") == H


def test_a_tree_ending_in_the_trailer_names_its_holder():
    assert trailer_holder([H, T], {"agent": ["/x/wo/tooling/agent-a321"]}, "tooling/agent-a321") == T


def test_a_tree_that_only_ends_in_the_same_letters_is_not_named():
    assert trailer_holder([H], {"r370": ["/x/wo/orc-r370"]}, "r370") is None


def test_no_trailer_names_nobody():
    assert trailer_holder([H, T], HOMES, None) is None
    assert trailer_holder([H, T], HOMES, "") is None


def test_a_detached_head_names_nobody():
    assert trailer_holder([H, T], HOMES, "HEAD") is None


def test_a_trailer_naming_two_holders_names_nobody():
    assert trailer_holder([H, T], {"r370": ["wo/shared"], "agent": ["/x/wo/shared"]}, "wo/shared") is None


def test_a_non_holder_is_never_named():
    assert trailer_holder([T], HOMES, "wo/orc/r370") is None
