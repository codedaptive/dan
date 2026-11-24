"""Pull landing into a work order and land its conflict resolution in a throwaway repository."""
import importlib
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_landing_merged")
git = setup.git_out


@pytest.mark.parametrize("mode", ["conflict", "clean-configured-landing", "integration"])
def test_wo_pull_landing(tmp_path, monkeypatch, mode):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    quiet_seed(repo)
    git(repo, "config", "user.name", "fixture")
    git(repo, "config", "user.email", "fixture@example.invalid")
    (repo / "A").mkdir()
    (repo / "A/value").write_text("base\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    git(repo, "branch", "integration")
    landing = "candidate" if mode == "clean-configured-landing" else "landing"
    git(repo, "branch", landing)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[[lanes]]\nname = "A"\npath = "A"\n[land]\nseed_index = false\n'
                        + (f'landing = "{landing}"\n' if mode == "clean-configured-landing" else ""))
    team = cl.Team(manifest)
    team.notify = Mock()
    cl.cmd_wo_cut(team, SimpleNamespace(zone="A", wo="older"))
    older = team.wo("older")
    old_tree = Path(older["tree"])
    (old_tree / "A/value").write_text("older\n")
    (old_tree / "A/older").write_text("older only\n")
    git(old_tree, "add", "-A")
    git(old_tree, "commit", "-qm", "older")
    landing_tip = git(old_tree, "rev-parse", "HEAD")
    git(repo, "branch", "-f", landing, landing_tip)
    cl.cmd_wo_cut(team, SimpleNamespace(zone="A", wo="w"))
    rec = team.wo("w")
    tree = Path(rec["tree"])
    if mode == "conflict":
        (tree / "A/value").write_text("w\n")
    (tree / "A/w").write_text("w only\n")
    git(tree, "add", "-A")
    git(tree, "commit", "-qm", "w")
    if mode == "integration":
        git(repo, "checkout", "-q", "integration")
        (repo / "A/integration").write_text("integration only\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "integration")
    result = subprocess.run([str(setup.LAND), str(manifest), "wo-pull", "w",
                             *([] if mode == "integration" else ["--landing"])],
                            capture_output=True, text=True)
    assert result.returncode == (2 if mode == "conflict" else 0), result.stdout + result.stderr
    if mode == "conflict":
        merge_head = setup.git(tree, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False)
        assert merge_head.stdout.strip() == landing_tip, result.stdout + result.stderr
        (tree / "A/value").write_text("resolved\n")
        git(tree, "add", "A/value")
        git(tree, "commit", "-qm", "resolve landing")
        assert cl.carried_check(team, [rec], cl.open_records, cl.entry_path) is None
        assert set(cl.check_work_order(team, rec)) == {"A/value", "A/w"}
        commit, conflicts = cl.merge_landing_member(team, rec["base"], landing_tip, rec, git(tree, "rev-parse", "HEAD"))
        assert commit and not conflicts
        assert cl.move_landing(team, commit, landing_tip) is True
        assert git(repo, "rev-parse", landing) == commit
    elif mode == "integration":
        assert (tree / "A/integration").read_text() == "integration only\n"
        assert not (tree / "A/older").exists()
    else:
        assert (tree / "A/older").read_text() == "older only\n"
        assert (tree / "A/w").read_text() == "w only\n"
