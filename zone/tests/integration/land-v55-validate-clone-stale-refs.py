"""Local validation pushes into an existing shared clone after its source prunes a branch."""

import importlib
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

setup = importlib.import_module("land-v55-setup")


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_check_at_local_clone_with_stale_origin_ref(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    land = setup.load_entry("cl_validate_clone_stale_refs", run=None, env=setup.environment(home), clear=True, register=True)

    repo, clone = tmp_path / "repo", tmp_path / "validate"
    g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]

    def git(*args):
        return subprocess.run([*g, *map(str, args)], check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q", "-b", "main", repo)
    quiet_seed(repo)
    git("-C", repo, "commit", "-q", "--allow-empty", "-m", "base")
    git("-C", repo, "checkout", "-q", "-b", "stale")
    git("-C", repo, "commit", "-q", "--allow-empty", "-m", "stale")
    git("-C", repo, "checkout", "-q", "main")
    git("clone", "-q", "--shared", "--no-checkout", repo, clone)
    git("-C", repo, "branch", "-D", "stale")
    git("-C", repo, "reflog", "expire", "--expire=now", "--all")
    git("-C", repo, "gc", "--prune=now")
    git("-C", repo, "commit", "-q", "--allow-empty", "-m", "new")
    h = git("-C", repo, "rev-parse", "HEAD")

    monkeypatch.setattr(land, "ensure_land_check", lambda team, tier: None)
    monkeypatch.setattr(land, "run_land_check", lambda team, tier, commit, group, **kw: {"hash": commit, "result": "pass"})
    result = land.check_at(SimpleNamespace(repo=repo), {"local": True, "host": "local", "path": str(clone), "suite": "test"}, h, "validation")

    assert result["result"] == "pass", result
    assert result["hash"] == h
    assert git("-C", clone, "rev-parse", f"refs/codeteam/check/{h[:12]}") == h


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
