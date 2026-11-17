"""The provenance hook's command rewrite (share/claude-hooks/provenance.py; Bob, 2026-10-31, decision 99): the trailers
go on a `git commit` and on nothing else. `git commit-tree` and `git commit-graph` are other commands: rewriting them
turned an upstream PR lead's commit-tree into a porcelain commit under the session's name, which the backup then
mirrored (Orc-Codegraph #4614, D549). Unit tests (rule 11): the pure functions only, no git and no stdin."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("provenance", ROOT / "share" / "claude-hooks" / "provenance.py")
provenance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(provenance)

ADD = " --trailer 'Agent: lead'"


def test_a_commit_is_one():
    assert provenance.is_commit("git commit -m x")
    assert provenance.is_commit("git commit --amend --no-edit")
    assert provenance.is_commit("git -C /w/tree commit -m x")
    assert provenance.is_commit("cd /w/tree && git commit")


def test_plumbing_and_other_subcommands_are_not():
    assert not provenance.is_commit("git commit-tree 360941d0 -p e2af4146 -m 'feat(scan): x'")
    assert not provenance.is_commit("git commit-graph write --reachable")
    assert not provenance.is_commit("git log --grep commit")
    assert not provenance.is_commit("git -C /w/tree commit-tree t -p p -m m")


def test_the_trailers_go_after_commit():
    assert provenance.add_trailers("git commit -m x", ADD) == "git commit --trailer 'Agent: lead' -m x"
    assert provenance.add_trailers("git -C /w commit --amend", ADD) == "git -C /w commit --trailer 'Agent: lead' --amend"


def test_a_model_written_trailer_is_dropped():
    assert (provenance.add_trailers("git commit --trailer 'Model: mine' -m x", ADD)
            == "git commit --trailer 'Agent: lead' -m x")


def test_commit_tree_is_left_as_it_is():
    cmd = "git commit-tree 360941d0 -p e2af4146 -m 'feat(scan): x'"
    assert provenance.add_trailers(cmd, ADD) == cmd


def test_the_commit_dir_skips_commit_tree():
    assert provenance.commit_dir("git -C /w/tree commit -m x", "/cwd") == "/w/tree"
    assert provenance.commit_dir("cd /w/tree && git commit -m x", "/cwd") == "/w/tree"
