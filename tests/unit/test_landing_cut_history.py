# codechi:test zit
"""A pull into a work order tree merges the branch asked for and leaves its conflicts there."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.testing.landing_review import review_case


@pytest.mark.parametrize("target,conflict", [("integration", False), ("landing", False), ("landing", True)])
def test_pull_uses_selected_branch_and_leaves_conflicts_for_resolution(shared_files, monkeypatch, capsys, target, conflict):
    from dan.landing.wo_trees import pull

    team, ports = review_case(shared_files)
    rec = dict(tree="/work", wo="w")
    monkeypatch.setattr(pull, "out", Mock(return_value=""))
    git = Mock(return_value=SimpleNamespace(returncode=int(conflict)))
    monkeypatch.setattr(pull, "git", git)
    monkeypatch.setattr(pull, "merge_failure", Mock(return_value="conflicted in A/value"))
    assert pull.wo_pull(ports, team, rec, landing=target == "landing") == (2 if conflict else 0)
    git.assert_called_once_with(ports, "/work", "merge", "--no-edit", "-q", target, check=False)
    if conflict:
        assert "Resolve it in the work order tree" in capsys.readouterr().out
