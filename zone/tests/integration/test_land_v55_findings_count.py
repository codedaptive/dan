"""Exercise findings-count against real fixture records and the CLI."""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="repo integration group only",
)


@pytest.fixture
def findings_team():
    with tempfile.TemporaryDirectory(prefix="findings-count-zit-", dir=ROOT) as folder:
        root = Path(folder)
        home = root / "home"
        home.mkdir()
        repo = root / "repo"
        repo.mkdir()
        team = root / "team"
        land = team / "land"
        findings = land / "findings"
        findings.mkdir(parents=True)
        (findings / "f.json").write_text(json.dumps([
            {"kind": "comment", "by": "Kong", "what": "Reason: comment-false. x", "zone": "app", "time": "2026-11-16T11:40:00-06:00"},
            {"kind": "test", "by": "Nagatha", "what": "no tag", "zone": "app", "time": "2026-11-16T11:50:00-06:00"},
            {"kind": "comment", "by": "Kong", "what": "Reason: code-wrong. y", "zone": "cli", "time": "2026-11-16T10:00:00-06:00"},
        ]))
        sent = land / "sent-back"
        sent.mkdir()
        (sent / "a.json").write_text(json.dumps({"change_id": "a", "commit_id": "c", "zone": "app", "time": "2026-11-16T09:00:00-06:00", "findings": [{"where": "a.py:1", "severity": 3, "what": "Reason: comment-false. z"}]}))
        manifest = root / "fixture.toml"
        manifest.write_text(
            f'repo = {json.dumps(str(repo))}\n'
            f'worktree_root = {json.dumps(str(team))}\n'
            '[[lanes]]\nname = "app"\npath = "app"\n'
            '[land]\nv55 = true\nnotify = "true"\n'
        )
        yield SimpleNamespace(root=root, land=land, manifest=manifest, env={
            "PATH": os.environ.get("PATH", os.defpath), "HOME": str(home),
            "TMPDIR": str(root), "LC_ALL": "C", "XDG_CONFIG_HOME": str(home / ".config"),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "PYTHONDONTWRITEBYTECODE": "1",
        })


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


@pytest.mark.parametrize("ccjin", [False, True], ids=["non-ccjin", "ccjin"])
@pytest.mark.parametrize("options,expected", [
    ([], "findings 4: land/findings 3, sent-back 1, G2 0\n"
         "by kind: comment 2, (none) 1, test 1\n"
         "by Reason: comment-false 2, (none) 1, code-wrong 1\n"
         "by raiser: Kong 3, Nagatha 1\n"),
    (["--json"], '{\n "total": 4,\n "findings": 3,\n "sent_back": 1,\n "g2": 0,\n'
         ' "kind": {\n  "comment": 2,\n  "(none)": 1,\n  "test": 1\n },\n'
         ' "reason": {\n  "comment-false": 2,\n  "(none)": 1,\n  "code-wrong": 1\n },\n'
         ' "by": {\n  "Kong": 3,\n  "Nagatha": 1\n }\n}\n'),
    (["--until", "2026-11-16T11:46-06:00"],
         "findings 3: land/findings 2, sent-back 1, G2 0\n"
         "by kind: comment 2, (none) 1\n"
         "by Reason: comment-false 2, code-wrong 1\n"
         "by raiser: Kong 3\n"),
], ids=["text", "json", "until"])
def test_cli_output_and_no_land_writes(findings_team, options, expected, ccjin):
    if ccjin:
        with findings_team.manifest.open("a") as manifest:
            manifest.write('root_files = ["jin.toml"]\n')
        count = 2 if "--until" in options else 3
        if "--json" in options:
            value = json.loads(expected)
            value["receipt"] = {"(not given)": count}
            expected = json.dumps(value, indent=1) + "\n"
        else:
            expected += f"by receipt: (not given) {count}\n"
    before = snapshot(findings_team.land)
    for name in ("queue", "reviews", "wo"):
        assert not (findings_team.land / name).exists()
    result = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "codeteam-land"), str(findings_team.manifest),
         "findings-count", *options],
        cwd=findings_team.root, env=findings_team.env, stdin=subprocess.DEVNULL,
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stderr == ""
    assert result.stdout == expected
    assert snapshot(findings_team.land) == before
    for name in ("queue", "reviews", "wo"):
        assert not (findings_team.land / name).exists()


def test_removed_request_g2_findings_are_counted(findings_team, monkeypatch):
    setup = importlib.import_module("land-v55-setup")
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    repo = findings_team.root / "repo"
    env = {**findings_team.env, **setup.COMMITTER}
    setup.git(repo, "init", "-q", "-b", "main", env=env)
    setup.git(repo, "-c", "commit.gpgSign=false", "commit", "--allow-empty", "-qm", "base", env=env)
    tree = findings_team.root / "team" / "wo" / "app" / "request"
    tree.parent.mkdir(parents=True)
    setup.git(repo, "worktree", "add", "-q", "-b", "wo/app/request", str(tree), env=env)
    git_dir = Path(setup.git(tree, "rev-parse", "--absolute-git-dir", env=env).stdout.strip())
    reviews = [
        {"unit": "A", "review": "change-reviewer", "verdict": "FAIL", "security": False,
         "time": "2026-11-24T10:00:00+00:00", "findings": [
             {"where": "app/a.py:1", "reason": "code-wrong", "kind": "code", "text": "wrong",
              "severity": None, "owner": "app", "wo": "request"}]},
        {"unit": "B", "review": "spec-guard-check", "verdict": "FAIL", "security": False,
         "time": "2026-11-24T11:00:00+00:00", "findings": [
             {"where": "app/b.py:2", "reason": "comment-false", "kind": "comment", "text": "stale",
              "severity": None, "owner": "app", "wo": "request"}]},
        {"unit": "C", "review": "change-reviewer", "verdict": "FAIL", "security": True,
         "time": "2026-11-24T12:00:00+00:00", "findings": [
             {"where": "app/c.py:3", "reason": "security-reason", "kind": "security", "text": "secret",
              "severity": 2, "owner": "app", "wo": "request"}]},
    ]
    (git_dir / "codeteam-test-guards.json").write_text(json.dumps({"reviews": reviews}))
    (findings_team.land / "findings" / "f.json").unlink()
    (findings_team.land / "sent-back" / "a.json").unlink()
    cl = setup.load_entry("cl_g2_findings_count", run=None, register=True)
    team = cl.Team(findings_team.manifest)
    monkeypatch.setattr(cl.codeteam_jj, "remove_folder", lambda *args, **kwargs: shutil.rmtree(tree))
    cl.remove_request_tree(team, {"wo": "request", "zone": "app", "tree": str(tree),
                                  "workspace": "request", "joined": "2026-11-24"})
    assert not tree.exists()
    result = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "codeteam-land"), str(findings_team.manifest), "findings-count"],
        cwd=findings_team.root, env=findings_team.env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert all(token in lines[0] for token in ("findings 2", "land/findings 0", "sent-back 0", "G2 2"))
    reasons = next(line for line in lines if line.startswith("by Reason:")).split(": ", 1)[1]
    assert dict(item.rsplit(" ", 1) for item in reasons.split(", ")) == {"code-wrong": "1", "comment-false": "1"}
    carried = [json.loads(line) for line in (team.dir / "reviews" / "app.jsonl").read_text().splitlines()]
    assert len(carried) == 2
    for saved, row in zip(carried, reviews[:2]):
        assert {key: saved[key] for key in ("zone", "wo", "unit", "review", "time")} == {
            "zone": "app", "wo": "request", "unit": row["unit"], "review": row["review"], "time": row["time"]}
        assert [{key: finding[key] for key in ("where", "reason", "kind")} for finding in saved["findings"]] == [
            {key: finding[key] for key in ("where", "reason", "kind")} for finding in row["findings"]]

