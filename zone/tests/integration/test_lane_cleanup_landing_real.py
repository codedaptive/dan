"""Landing keeps commits made after the guard in a real Git worktree."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_cleanup_real", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def git(repo, *args, check=True):
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True,
                            env=dict(os.environ, GIT_CONFIG_NOSYSTEM="1"))
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.strip() if check else result


@pytest.fixture
def landing(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "fixture")
    git(repo, "config", "user.email", "fixture@example.invalid")
    git(repo, "config", "core.hooksPath", str(tmp_path / "no-hooks"))
    (repo / "value").write_text("base\n")
    git(repo, "add", "value")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "branch", "landing")
    tree = tmp_path / "worktree"
    git(repo, "worktree", "add", "-qb", "wo/A/agent-moved1", str(tree), "main")
    (tree / "value").write_text("queued\n")
    git(tree, "commit", "-qam", "queued change")
    tip = git(tree, "rev-parse", "HEAD")
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        'guard = "Kong"\n[[lanes]]\nname = "A"\npath = "A"\n'
                        '[land]\norchestrator = "Skippy"\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    team.save_wo({"wo": "agent-moved1", "zone": "A", "branch": "wo/A/agent-moved1", "tree": str(tree),
                  "base": base, "tip": tip})
    path = team.dir / "queue" / "agent-moved1.json"
    path.write_text(json.dumps({"wo": "agent-moved1", "wos": ["agent-moved1"], "tip": tip, "base": base,
                                "zones": ["A"], "review": "land", "state": "waiting"}))
    return team, path, tree, tip


def land(team, path, move=None):
    with patch.object(cl, "v54_orc_refusal", return_value=None), \
            patch.object(cl, "integration_holders", return_value=[]), \
            patch.object(cl, "landing_recheck", return_value=False), \
            patch.object(cl, "landing_bookkeeping"), \
            patch.object(cl, "move_landing", side_effect=move or cl.move_landing):
        return cl.land_entry(team, path)


def test_landing_keeps_branch_moved_after_guard_and_records_queued_tip(landing):
    team, path, tree, tip = landing
    real_move = cl.move_landing
    later = []

    def commit_after_guard(team, merged, old):
        assert git(tree, "rev-parse", "HEAD") == tip
        (tree / "value").write_text("later\n")
        git(tree, "commit", "-qam", "later change")
        later.append(git(tree, "rev-parse", "HEAD"))
        return real_move(team, merged, old)

    assert land(team, path, commit_after_guard) == 0
    assert len(later) == 1
    branch = git(team.repo, "rev-parse", "--verify", "refs/heads/wo/A/agent-moved1", check=False)
    assert branch.returncode == 0, "later commit's branch was deleted during landing cleanup"
    assert branch.stdout.strip() == later[0]
    assert git(team.repo, "rev-parse", f"{later[0]}^" ) == tip
    assert tree.is_dir()
    assert git(tree, "symbolic-ref", "HEAD") == "refs/heads/wo/A/agent-moved1"
    assert str(tree) in git(team.repo, "worktree", "list", "--porcelain")
    assert git(team.repo, "rev-parse", "refs/landed/agent-moved1") == tip
    record = json.loads(team.wo_file("agent-moved1").with_suffix(".landed.json").read_text())
    assert record["kept_branch"] == {"tip": tip, "head": later[0]}
    team.notify.assert_called_once()
    to, kind, text = team.notify.call_args.args
    assert (to, kind) == ("Coord-A", "NOTE")
    assert text.startswith("agent-moved1: landed at")
    assert all(value in text for value in ("wo/A/agent-moved1", tip[:10], later[0][:10]))


def test_landing_unmoved_branch_removes_ref_and_worktree(landing):
    team, path, tree, tip = landing
    assert land(team, path) == 0
    assert git(team.repo, "rev-parse", "--verify", "refs/heads/wo/A/agent-moved1", check=False).returncode != 0
    assert not tree.exists()
    assert git(team.repo, "rev-parse", "refs/landed/agent-moved1") == tip
    team.notify.assert_not_called()
