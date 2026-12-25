# codechi:test zit
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.ccjin import Check, FakeJin
from dan.landing.checks.record import record_tool_check
from dan.landing.folders import join as joining
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow


@pytest.mark.parametrize("scenario,expected_held,expected_rows,expected_notice", [
    ("finding-first", [["app/one.py:1", "first"]],
     [("app/one.py:1", "first")], "app/one.py:1: first"),
    ("finding-rejoin", [["app/one.py:1", "first"], ["app/two.py:2", "second"]],
     [("app/one.py:1", "first"), ("app/two.py:2", "second")], "app/two.py:2: second"),
])
def test_join_holds_only_new_findings(tmp_path, monkeypatch, scenario, expected_held, expected_rows, expected_notice):
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.fail("This test needs the real ccwuji on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    monkeypatch.delenv("MAKEFILES", raising=False)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/own.txt").write_text("before\n")
    git(repo, "add", "app")
    git(repo, "commit", "-m", "base")
    old = git(repo, "rev-parse", "HEAD")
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
    ports.jin = FakeJin(ports.clock, {"own": Check((), lambda _: True)})
    ports.proc.spawn_detached = Mock()
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"]})
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    request = tmp_path / "wo/app/rwt-R"
    ports.history.wuji.request_folder(repo, "app", "rwt-R", request, ("app",))
    (request / "app/own.txt").write_text("request change\n")
    ports.history.wuji.save(request, ("app/own.txt",), "request change")
    rec = {"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
           "tree": str(request), "zone_boundary": old, "paths": ["app"]}
    findings = [{"kind": "security", "where": "app/one.py:1", "text": "first", "severity": "high"}]
    held = team.dir / "security-held/app.jsonl"
    if scenario == "finding-rejoin":
        findings.append({"kind": "security", "where": "app/two.py:2", "text": "second", "severity": "high"})
        rec.update(joined="earlier", findings_held=[["app/one.py:1", "first"]])
        held.parent.mkdir(parents=True, exist_ok=True)
        held.write_text(json.dumps(findings[0]) + "\n")
    guard = Path(git(request, "rev-parse", "--absolute-git-dir")) / "codeteam-test-guards.json"
    guard.write_text(json.dumps({"reviews": [{"findings": findings}]}))
    team.save_wo(rec)
    record_tool_check(ports, team, request, "R", [], 0)

    joining.cmd_join(ports, team, SimpleNamespace(wo="R"))

    saved = team.wo("R")
    assert saved["findings_held"] == expected_held
    rows = [json.loads(line) for line in held.read_text().splitlines()]
    assert [(row["where"], row["text"]) for row in rows] == expected_rows
    assert ports.proc.spawn_detached.call_count == 1
    notice = ports.proc.spawn_detached.call_args.args[0][2]
    assert " NOTE Orchestrator " in notice and expected_notice in notice
    assert saved["zone_boundary"] == old
    assert saved.get("rebases", 0) == 0
    joined = git(repo, "rev-parse", "zone/app")
    assert git(repo, "rev-parse", joined + "^") == old
    assert git(repo, "show", joined + ":app/own.txt") == "request change"
    assert [call[3] for call in ports.jin.calls] == [old]
    assert not list((team.dir / "findings").glob("*.json*"))
