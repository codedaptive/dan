# codechi:test zit
import json
from pathlib import Path
from unittest.mock import Mock

import pytest


def test_remove_joined_holds_and_raises_only_new_findings(tmp_path, monkeypatch):
    import os
    import shutil
    import subprocess

    from dan.landing.folders.remove import remove_request_tree
    from dan.program.landing import open_landing
    from dan.program.wujiflow import workflow

    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.fail("This test needs the real ccwuji on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/file").write_text("base\n")
    git(repo, "add", "app")
    git(repo, "commit", "-m", "base")
    remote = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "origin", "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\njin = 2\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    ports.proc.spawn_detached = Mock()
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"]})
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    tree = tmp_path / "wo/app/rwt-R"
    ports.history.wuji.request_folder(repo, "app", "rwt-R", tree, ("app",))
    findings = [{"kind": "security", "where": "app/one.py:1", "text": "first", "severity": "high"},
                {"kind": "security", "where": "app/two.py:2", "text": "second", "severity": "high"}]
    guard = Path(git(tree, "rev-parse", "--absolute-git-dir")) / "codeteam-test-guards.json"
    guard.write_text(json.dumps({"reviews": [{"findings": findings}]}))
    rec = {"wo": "R", "zone": "app", "workspace": "rwt-R", "tree": str(tree), "joined": "earlier",
           "findings_held": [["app/one.py:1", "first"]]}
    team.save_wo(rec)
    held = team.dir / "security-held/app.jsonl"
    held.parent.mkdir(parents=True, exist_ok=True)
    held.write_text(json.dumps(findings[0]) + "\n")

    remove_request_tree(ports, team, rec)

    assert [(row["where"], row["text"]) for row in map(json.loads, held.read_text().splitlines())] == [
        ("app/one.py:1", "first"), ("app/two.py:2", "second")]
    assert ports.proc.spawn_detached.call_count == 1
    notice = ports.proc.spawn_detached.call_args.args[0][2]
    assert " NOTE Orchestrator " in notice and "app/two.py:2: second" in notice
    assert not tree.exists()
