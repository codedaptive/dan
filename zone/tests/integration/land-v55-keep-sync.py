"""Keep-sync against a scratch origin and the real reference guard."""
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
LAND = ROOT / "bin" / "codeteam-land"
PYTHON = "/opt/homebrew/bin/python3"


def git(case, *args, check=True):
    return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                          cwd=case.repo, env=case.env, capture_output=True, text=True, check=check)


def land(case, *args, check=False):
    return subprocess.run([PYTHON, str(LAND), str(case.manifest), *args],
                          cwd=case.repo, env=case.env, capture_output=True, text=True, check=check)


def manifest(case, base):
    case.manifest.write_text(f'repo = "{case.repo}"\nworktree_root = "{case.root / "team"}"\n'
                             f'base = "{base}"\nbranch_keep = ["release"]\n'
                             '[land]\norchestrator = "Skippy"\nv55 = true\n')


def commit(case, parent=None):
    tree = git(case, "rev-parse", "HEAD^{tree}").stdout.strip()
    args = ["commit-tree", tree]
    if parent:
        args.extend(["-p", parent])
    return git(case, *args, "-m", "scratch commit").stdout.strip()


def push_release(case, new, force=False):
    refspec = f'{"+" if force else ""}{new}:refs/heads/release'
    git(case, "push", "-q", "origin", refspec)


@pytest.fixture
def case(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(tmp_path / "queue"))
    env.pop("CODETEAM_LAND_TOOL", None)
    case = SimpleNamespace(root=tmp_path, repo=repo, env=env, manifest=tmp_path / "scratch.toml")
    git(case, "init", "-q", "-b", "main")
    git(case, "commit", "-q", "--allow-empty", "-m", "initial")
    git(case, "branch", "release")
    git(case, "branch", "other")
    git(case, "init", "-q", "--bare", str(tmp_path / "origin.git"))
    git(case, "remote", "add", "origin", str(tmp_path / "origin.git"))
    git(case, "push", "-q", "origin", "release:release")
    manifest(case, "main")
    land(case, "install-hook", check=True)
    return case


def test_fast_forward_moves_kept_branch_to_origin(case):
    old = git(case, "rev-parse", "refs/heads/release").stdout.strip()
    new = commit(case, old)
    push_release(case, new)
    result = land(case, "keep-sync", "release")
    assert result.returncode == 0, result.stderr
    assert git(case, "rev-parse", "refs/heads/release").stdout.strip() == new
    assert result.stdout.splitlines()[-1] == f"release {old[:12]} -> {new[:12]}"


def test_rewritten_origin_is_refused_and_local_branch_unchanged(case):
    old = git(case, "rev-parse", "refs/heads/release").stdout.strip()
    push_release(case, commit(case), force=True)
    result = land(case, "keep-sync", "release")
    assert result.returncode == 5
    assert "not a fast-forward" in result.stderr
    assert git(case, "rev-parse", "refs/heads/release").stdout.strip() == old


def test_base_is_refused_and_unchanged(case):
    old = git(case, "rev-parse", "refs/heads/main").stdout.strip()
    result = land(case, "keep-sync", "main")
    assert result.returncode == 5
    assert "is the base" in result.stderr
    assert git(case, "rev-parse", "refs/heads/main").stdout.strip() == old


def test_unlisted_branch_is_refused_and_unchanged(case):
    old = git(case, "rev-parse", "refs/heads/other").stdout.strip()
    result = land(case, "keep-sync", "other")
    assert result.returncode == 5
    assert "not in branch_keep" in result.stderr
    assert git(case, "rev-parse", "refs/heads/other").stdout.strip() == old


def test_stale_guard_is_regenerated_before_fast_forward(case):
    old = git(case, "rev-parse", "refs/heads/release").stdout.strip()
    new = commit(case, old)
    push_release(case, new)
    manifest(case, "release")
    land(case, "install-hook", check=True)
    manifest(case, "main")
    result = land(case, "keep-sync", "release")
    assert result.returncode == 0, result.stderr
    assert git(case, "rev-parse", "refs/heads/release").stdout.strip() == new
    refused = git(case, "update-ref", "refs/heads/main", new, old, check=False)
    assert refused.returncode != 0
    assert "only codeteam-land moves refs/heads/main" in refused.stderr
    assert git(case, "rev-parse", "refs/heads/main").stdout.strip() == old


def test_symbolic_kept_branch_refused_without_changing_base_or_positions(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(tmp_path / "queue"))
    env.pop("CODETEAM_LAND_TOOL", None)
    case = SimpleNamespace(root=tmp_path, repo=repo, env=env, manifest=tmp_path / "scratch.toml")
    git(case, "init", "-q", "-b", "develop")
    git(case, "commit", "-q", "--allow-empty", "-m", "initial")
    old = git(case, "rev-parse", "refs/heads/develop").stdout.strip()
    git(case, "branch", "release")
    git(case, "init", "-q", "--bare", str(tmp_path / "origin.git"))
    git(case, "remote", "add", "origin", str(tmp_path / "origin.git"))
    git(case, "push", "-q", "origin", "release:release")
    manifest(case, "develop")
    land(case, "install-hook", check=True)
    git(case, "branch", "-D", "release")
    git(case, "symbolic-ref", "refs/heads/release", "refs/heads/develop")
    push_release(case, commit(case, old))
    positions = tmp_path / "team" / "land" / "v55-positions.json"
    positions.parent.mkdir(parents=True, exist_ok=True)
    positions.write_bytes(b'{"fixture": "unchanged"}\n')
    before = positions.read_bytes()

    result = land(case, "keep-sync", "release")

    assert result.returncode == 5, result.stderr
    assert "is a symbolic ref to refs/heads/develop" in result.stderr
    assert git(case, "rev-parse", "refs/heads/develop").stdout.strip() == old
    assert git(case, "symbolic-ref", "refs/heads/release").stdout.strip() == "refs/heads/develop"
    assert positions.read_bytes() == before


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
