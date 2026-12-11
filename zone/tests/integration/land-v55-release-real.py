"""The publisher's release against a scratch repository and bare remote."""
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_release_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("case,expected,token", [
    ("not-switched", 5, "not switched to the release step"),
    ("wrong-seat", 5, "Backporter"),
    ("no-validation", 3, "validate-run"),
    ("not-develop", 3, ""),
    ("main-not-ancestor", 3, ""),
    ("security-open", 3, "CH1#1"),
    ("security-closed", 0, ""),
    ("pass", 0, ""),
    ("hotfix-missing", 3, "hotfix-tested"),
    ("hotfix-tested", 0, ""),
])
def test_release(ccwuji_sandbox, monkeypatch, case, expected, token):
    root, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["develop", "integration"], remote="origin.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    initial = command(repo, "git", "rev-parse", "main")
    commit = command(repo, "git", "commit-tree", "HEAD^{tree}", "-p", initial, "-m", "develop change")
    command(repo, "git", "update-ref", "refs/heads/develop", commit)
    command(repo, "git", "branch", "candidate", initial)
    command(repo, "git", "push", "origin", "develop", "candidate")
    main_before = initial
    if case == "not-develop":
        commit = command(repo, "git", "commit-tree", "HEAD^{tree}", "-p", commit, "-m", "unpublished change")
    if case == "main-not-ancestor":
        main_before = command(repo, "git", "commit-tree", "HEAD^{tree}", "-p", initial, "-m", "side change")
        command(repo, "git", "update-ref", "refs/heads/main", main_before)
        command(repo, "git", "push", "origin", "main")
    cl.codeteam_jj.setup_repo(repo, base="develop", integration="integration",
                              zones={"app": ["app"]}, runs_ccjin=False)
    manifest = root / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root))}\n'
                        'base = "develop"\nintegration = "integration"\n'
                        '[[assistants]]\nname = "Backporter"\n'
                        f'[land]\nv55 = true\nrelease = {str(case != "not-switched").lower()}\n')
    land = root / "land"
    land.mkdir(exist_ok=True)
    if case not in ("hotfix-missing", "hotfix-tested"):
        result = "fail" if case == "no-validation" else "pass"
        (land / "validation-results.jsonl").write_text(json.dumps({"commit": commit, "result": result, "tests": []}) + "\n")
    if case.startswith("security-"):
        (land / "v55-published.jsonl").write_text(json.dumps({"commit": commit, "change_id": "CH1", "zone": "app"}) + "\n")
        (land / "findings").mkdir()
        finding = {"id": "CH1#1", "kind": "security", "state": case.removeprefix("security-"),
                   "severity": 1, "where": "app/x.py:3", "zone": "app"}
        (land / "findings" / "CH1.json").write_text(json.dumps([finding]))
    if case == "hotfix-tested":
        ccwuji(repo, "evidence", "add", "hotfix-tested", commit, "--actor", "codeteam-land")
    monkeypatch.setenv("CODETEAM_SESSION", "orc" if case == "wrong-seat" else "Backporter")
    args = [str(Path(__file__).resolve().parents[3] / "bin" / "codeteam-land"), str(manifest), "release", commit]
    if case.startswith("hotfix-"):
        args.append("--hotfix")
    result = subprocess.run(args, cwd=repo, text=True, capture_output=True)
    assert result.returncode == expected, result.stderr
    if token:
        assert len(result.stderr.splitlines()) == 1 and token in result.stderr
    for branch in ("main", "candidate"):
        target = commit if expected == 0 else main_before if branch == "main" else initial
        assert command(repo, "git", "rev-parse", f"refs/heads/{branch}") == target
        assert command(root / "origin.git", "git", "rev-parse", f"refs/heads/{branch}") == target
    if expected == 0:
        assert command(repo, "git", "rev-parse", "HEAD") == commit
        assert subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=repo, capture_output=True).returncode == 1
