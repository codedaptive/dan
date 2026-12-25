# codechi:test zit
"""Choose the commits that are a work order's own."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.review import history
from dan.testing.landing_review import review_case


@pytest.mark.parametrize("merged,expected", [("automatic", True), ("edited", False)])
def test_hand_edits_to_a_merge_stay_in_review(shared_files, monkeypatch, merged, expected):
    team, ports = review_case(shared_files)
    monkeypatch.setattr(history, "out", Mock(side_effect=["tip first second", merged]))
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout="automatic\n"))
    monkeypatch.setattr(history, "git", git)
    assert history._clean_auto_merge(team, "tip", ports=ports) is expected
    git.assert_called_once_with(ports, team.repo, "merge-tree", "--write-tree", "first", "second", check=False)


@pytest.mark.parametrize("partners,first,other,merges,clean,expected", [
    ([], [], [], [], False, ["a", "b", "side"]),
    (["partner"], ["a", "m"], ["b"], ["m"], True, ["a", "side"]),
    (["partner"], ["a", "m"], ["b"], ["m"], False, ["a", "side", "m"]),
    (["partner"], ["a", "b"], ["b"], [], False, ["a", "b", "side"]),
    (["partner"], ["a", "m"], ["b", "m"], ["m"], False, ["a", "side", "m"]),
    (["partner"], ["a"], ["b", "m"], ["m"], False, ["a", "side"]),
], ids=["lone", "partner", "hand-edit", "fast-forward", "shared-edit", "partner-edit"])
def test_merge_ownership_keeps_side_work_and_shared_edits(shared_files, monkeypatch, partners, first, other,
                                                          merges, clean, expected):
    team, ports = review_case(shared_files)
    chains = {"tip": first, "partner": other}
    monkeypatch.setattr(history, "_first_parent_commits", lambda t, tip, *, ports: set(chains[tip]))
    monkeypatch.setattr(history, "_clean_auto_merge", Mock(return_value=clean))
    monkeypatch.setattr(history, "landed_refs", Mock(return_value=["landing"]))
    monkeypatch.setattr(history, "out", Mock(side_effect=["\n".join(merges), "changed"]))
    review = Mock(return_value=["a", "b", "side"])
    monkeypatch.setattr(history, "review_range", review)
    assert history.own_commits(team, "tip", partners, ["seen"], ports=ports) == expected
    review.assert_called_once_with(team, "tip", ["seen"], ports=ports)
