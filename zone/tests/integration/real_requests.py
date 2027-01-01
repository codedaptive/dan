import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.landing.checks.record import record_tool_check
from dan.model.process import Result
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow


def checkpoint_binary():
    value = os.environ.get("CCWUJI_TEST_BINARY", "")
    path = Path(value)
    if not (path.is_absolute() and path.is_file() and os.access(path, os.X_OK)):
        pytest.fail("CCWUJI_TEST_BINARY must be the absolute path of an executable checkpoint-capable ccwuji, "
                    f"got {value!r}")
    return value


def real_request(tmp_path, monkeypatch, *, lock=False, extra=False, checkpoint=False):
    binary = checkpoint_binary() if checkpoint else shutil.which("ccwuji")
    if binary is None:
        pytest.skip("ccwuji is not on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/own.txt").write_text("before\n")
    (repo / "app/zone.txt").write_text("before\n")
    if lock:
        (repo / "app/Cargo.lock").write_text("original lock\n")
    git(repo, "add", "app")
    if extra:
        (repo / "other").mkdir()
        (repo / "other/x.txt").write_text("outside\n")
        git(repo, "add", "other")
    git(repo, "commit", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    remote = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "origin", "main")
    if checkpoint:
        backup = tmp_path / "backup.git"
        git(tmp_path, "init", "--bare", str(backup))
        git(repo, "remote", "add", "backup", "ssh://checkpoints.invalid/backup.git")
        git(repo, "config", f"url.{backup}.insteadOf", "ssh://checkpoints.invalid/backup.git")
        hook = backup / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        + ('heads_remote = "backup"\n[v2]\nsave_push = true\n' if checkpoint else '')
                        + '[land]\nenabled = true\nv55 = true\njin = 2\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    team = ports.team(manifest)
    wuji = ports.history.wuji
    wuji.initialize(repo, "main", "integration", {"app": ["app"]},
                    checkpoint_remote="backup" if checkpoint else None)
    wuji.zone_folder(repo, "app", tmp_path / "zone-app")
    request = tmp_path / "wo/app/rwt-R"
    wuji.request_folder(repo, "app", "rwt-R", request, ("app",))
    return repo, ports, team, wuji, request, base, git


def real_join_case(tmp_path, monkeypatch):
    repo, ports, team, wuji, request, base, git = real_request(tmp_path, monkeypatch)
    (request / "app/own.txt").write_text("request change\n")
    wuji.save(request, ("app/own.txt",), "request change")
    team.save_wo({"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
                  "tree": str(request), "zone_boundary": base, "paths": ["app"]})
    ports.jin = FakeJin(ports.clock, {"own": Check((), lambda _: True)})
    record_tool_check(ports, team, request, "R", [], 0)
    return repo, ports, team, wuji, request, git


def jin_processes(ports, monkeypatch, prove):
    """Answer `ccting sync` and `ccjin prove` at proc.run; return one (verb, cwd, HEAD, argv) per launch."""
    calls = []
    run = ports.proc.run

    def answer(argv, **kwargs):
        words = list(argv)
        if words != ["ccting", "sync"] and words[:2] != [str(ports.here / "ccjin"), "prove"]:
            return run(argv, **kwargs)
        root = Path(kwargs["cwd"])
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                              capture_output=True, text=True).stdout.strip()
        calls.append((words[1], root, head, words))
        if words[1] == "sync":
            return Result(0)
        proof = {"inventory": 0, "answered": 0, "ran": 0, "remaining": 0, "tests": [], "refusal": None,
                 "findings": [], "feedback": []} | prove(root)
        Path(kwargs["stdout_log"]).write_text(json.dumps(proof))
        return Result(proof["exit"])

    monkeypatch.setattr(ports.proc, "run", answer)
    return calls
