#!/opt/homebrew/bin/python3 -u
"""A work order's own changes are measured from what its tree holds of landed work, not from today's integration
(Orc-Moot #3800(2) and #3801, creator #3812). A throwaway repo stands for a team: a tree cut before the v5.4 move
whose landing was later rewritten, a fix tree that merged landing, and an ordinary tree."""
import contextlib
import importlib.machinery
import importlib.util
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

ROOT = Path(__file__).resolve().parents[3]
SEED = tempfile.TemporaryDirectory(prefix="land-own-base-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_LAND_TOOL="1", CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def sh(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def commit(cwd: Path, path: str, text: str, msg: str) -> str:
    f = cwd / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)
    sh(cwd, "add", path)
    sh(cwd, "commit", "-qm", msg)
    return sh(cwd, "rev-parse", "HEAD")


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        sh(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        commit(repo, "A/a", "0", "base")


# No branch/worktree scenario has been created in the seed; each case builds its own history.
build_seed(SEED_REPO)
loader = importlib.machinery.SourceFileLoader("cl_own_base", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        manifest = root / "t.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                            '[[lanes]]\nname = "A"\npath = "A"\n[[lanes]]\nname = "B"\npath = "B"\n[land]\n')
        with patch.dict(os.environ, environment(home), clear=True):
            yield root, repo, sh(repo, "rev-parse", "HEAD"), cl.Team(manifest)


def test_a_tree_cut_before_the_move_counts_only_its_own_commit_after_landing_is_rewritten():
    with fixture() as (tmp, repo, base, team):
        sh(repo, "checkout", "-q", "-b", "integration")
        for n in range(3):
            commit(repo, f"B/b{n}", str(n), f"landed {n}\n\nRequest: x")
        old_tip = sh(repo, "rev-parse", "HEAD")
        tree = tmp / "tree"
        sh(repo, "worktree", "add", "-q", "-b", "wo/A/w", str(tree), old_tip)
        own = commit(tree, "A/a", "1", "own work")
        sh(repo, "checkout", "-q", "main")
        sh(repo, "branch", "landing", old_tip)                      # the move: landing is the old integration
        sh(repo, "branch", "-f", "integration", base)               # integration is base
        sh(repo, "update-ref", "refs/archive/landing-before-rewrite", old_tip)
        sh(repo, "checkout", "-q", "--detach", base)                 # the rewrite: same trees, new hashes
        for n in range(3):
            commit(repo, f"B/b{n}", str(n), f"landed {n}")
        sh(repo, "branch", "-f", "landing", "HEAD")
        sh(repo, "checkout", "-q", "main")
        assert cl.own_base(team, tree) == old_tip
        assert cl.review_range(team, own, []) == [own]
        assert cl.changed_files(tree, cl.own_base(team, tree)) == ["A/a"]
        # The command the reviewer is sent lists the same commits as the recorded range (codeteam-jj #3840).
        row = {"wo": "wo/A/w", "zone": "A", "feature": "f", "tip": own, "recipient": "Kong", "seen": {}}
        text = cl.stage3_request(team, [row])
        command = text.split("feature f): ", 1)[1].split("; codeteam-land", 1)[0]
        assert "refs/archive/landing-before-rewrite" in command, command
        listed = subprocess.run(shlex.split(command.replace(" -p ", " --format=%H ", 1)), check=True,
                                capture_output=True, text=True).stdout.split()
        assert listed == [own], listed


def test_a_fix_tree_that_merged_landing_counts_only_its_fix():
    with fixture() as (tmp, repo, base, team):
        sh(repo, "branch", "integration", base)
        sh(repo, "checkout", "-q", "-b", "landing")
        commit(repo, "B/broke", "x", "landed, breaks a test")
        landing_tip = sh(repo, "rev-parse", "HEAD")
        sh(repo, "checkout", "-q", "main")
        tree = tmp / "fix"
        sh(repo, "worktree", "add", "-q", "-b", "wo/A/fix", str(tree), "integration")
        sh(tree, "merge", "-q", "--no-edit", "landing")
        fix = commit(tree, "A/fix", "y", "the fix")
        assert cl.own_base(team, tree) == landing_tip
        assert cl.review_range(team, fix, []) == [fix]
        assert cl.changed_files(tree, cl.own_base(team, tree)) == ["A/fix"]


def test_an_ordinary_tree_is_measured_from_integration():
    with fixture() as (tmp, repo, base, team):
        sh(repo, "branch", "integration", base)
        sh(repo, "branch", "landing", base)
        tree = tmp / "w"
        sh(repo, "worktree", "add", "-q", "-b", "wo/A/w", str(tree), "integration")
        own = commit(tree, "A/a", "2", "own")
        assert cl.own_base(team, tree) == base
        assert cl.review_range(team, own, []) == [own]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
