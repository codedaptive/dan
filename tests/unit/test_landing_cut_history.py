# codechi:test zit
"""Worktree creation starts at integration and protects work left by an earlier cut."""
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.landing.wo_trees import cut
from dan.testing.landing_review import review_case


@pytest.mark.parametrize("v55", [True, False])
def test_git_cut_starts_and_records_at_integration(shared_files, monkeypatch, v55):
    team, ports = review_case(shared_files)
    team.v55, team.zones = v55, {"A": ["A"]}
    ports.warm_itest, ports.exclude_build_dirs = Mock(), Mock()
    for job in ("clear_stale_branch", "root_links", "prepare"):
        monkeypatch.setattr(cut, job, Mock())
    monkeypatch.setattr(cut, "link_team_skills", Mock(return_value=([], [])))
    add, read = Mock(), Mock(return_value="base")
    monkeypatch.setattr(cut, "git", add)
    monkeypatch.setattr(cut, "out", read)
    tree = cut.wo_cut_git(ports, team, "A", "fresh")
    assert tree == team.root / "wo/A/fresh"
    add.assert_called_once_with(ports, team.repo, "worktree", "add", "-q", "-b", "wo/A/fresh", str(tree), "integration")
    read.assert_called_once_with(ports, team.repo, "rev-parse", "integration")
    assert team.wo("fresh") == dict(wo="fresh", branch="wo/A/fresh", zone="A", tree=str(tree), base="base",
                                    cut=ports.now())


@pytest.mark.parametrize("state", ["empty", "own-work", "existing-tree", "absent"])
def test_stale_branch_is_archived_only_when_safe(shared_files, monkeypatch, state, capsys):
    team, ports = review_case(shared_files)
    path = team.root / "wo/A/left"
    if state == "existing-tree":
        shared_files.ensure_folder(path)
    git = Mock(side_effect=[SimpleNamespace(stdout="" if state == "absent" else "tip"),
                            SimpleNamespace(returncode=int(state == "own-work")), None, None, None])
    monkeypatch.setattr(cut, "git", git)
    if state in ("own-work", "existing-tree"):
        with pytest.raises(SystemExit) as error:
            cut.clear_stale_branch(ports, team, "wo/A/left", "left", path)
        reason = "commits of its own" if state == "own-work" else "a tree at"
        assert error.value.code == 5 and reason in capsys.readouterr().err
        assert git.call_count == 2
    else:
        cut.clear_stale_branch(ports, team, "wo/A/left", "left", path)
        if state == "absent":
            assert git.call_count == 1
        else:
            assert git.call_args_list[2:] == [
                call(ports, team.repo, "update-ref", "refs/archive/wo/left", "tip"),
                call(ports, team.repo, "worktree", "prune", check=False),
                call(ports, team.repo, "branch", "-D", "wo/A/left"),
            ]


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


def test_switch_off_cuts_git_worktree_without_creating_zone_folder(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    git_cut, folder = Mock(), Mock()
    monkeypatch.setattr(cut, "wo_cut_git", git_cut)
    monkeypatch.setattr(cut, "wo_cut_folder", folder)
    cut.cmd_wo_cut(ports, team, SimpleNamespace(wo="legacy", zone="app"))
    git_cut.assert_called_once_with(ports, team, "app", "legacy", False)
    folder.assert_not_called()
    assert not shared_files.exists(team.root / "zwt")
