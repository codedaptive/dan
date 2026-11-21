"""Ownership of unlanded commits, independent of git."""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_carried_order import Order
from codeteam_carried_commit_owners import commit_owners

EARLY = datetime.fromisoformat("2026-11-17T09:00:00+00:00")
LATE = datetime.fromisoformat("2026-11-17T10:00:00+00:00")
H = Order("r370", ["h2", "h1"], LATE)
T = Order("agent", ["h2", "h1"], EARLY)
HOMES = {"r370": ["wo/orc/r370", "/x/wo/orc/r370"],
         "agent": ["wo/tooling/agent-a321", "/x/wo/tooling/agent-a321"]}
TRAILERS = {"h2": "wo/orc/r370", "h1": "wo/orc/r370"}


def test_fast_forward_trailer_overrides_earlier_cut():
    assert commit_owners([H, T], HOMES, TRAILERS) == {"h2": "r370", "h1": "r370"}


def test_trailer_keeps_shared_commits_when_host_moves_on():
    moved = Order("r370", ["h3", "h2", "h1"], LATE)
    assert commit_owners([moved, T], HOMES, TRAILERS) == {"h3": "r370", "h2": "r370", "h1": "r370"}


def test_tree_path_suffix_alone_matches_trailer():
    assert commit_owners([H, T], {"r370": ["/x/wo/orc/r370"]}, TRAILERS) == {
        "h2": "r370", "h1": "r370"}


def test_strict_subset_precedes_earlier_cut():
    large = Order("large", ["a", "b"], EARLY)
    small = Order("small", ["a"], LATE)
    assert commit_owners([large, small], {}, {}) == {"a": "small", "b": "large"}


def test_unmatched_trailer_falls_back_to_subset():
    large = Order("large", ["a", "b"], EARLY)
    small = Order("small", ["a"], LATE)
    assert commit_owners([large, small], {}, {"a": "wo/missing"}) == {"a": "small", "b": "large"}


def test_detached_head_trailer_falls_back_to_earlier_cut():
    assert commit_owners([H, T], HOMES, {"h2": "HEAD", "h1": "HEAD"}) == {
        "h2": "agent", "h1": "agent"}


def test_ambiguous_trailer_falls_back_to_earlier_cut():
    homes = {"r370": ["wo/shared"], "agent": ["/x/wo/shared"]}
    assert commit_owners([H, T], homes, {"h2": "wo/shared"}) == {"h2": "agent", "h1": "agent"}


def test_equal_cut_uses_lexical_order_name():
    z = Order("z", ["z", "shared"], EARLY)
    a = Order("a", ["a", "shared"], EARLY)
    assert commit_owners([z, a], {}, {}) == {"z": "z", "a": "a", "shared": "a"}


def test_non_holder_trailer_does_not_override_holder():
    unrelated = Order("other", ["other"], EARLY)
    assert commit_owners([H, unrelated], {"other": ["wo/other"]}, {"h1": "wo/other"}) == {
        "h2": "r370", "h1": "r370", "other": "other"}
