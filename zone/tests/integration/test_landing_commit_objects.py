# codechi:test zit
"""Exercise squash source checks through the landing runtime."""
import json
import os
import shlex
import shutil
import signal
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders import commit_objects, partners
from dan.paths.fault_log import fault_log_path
from dan.program.landing import landing_ports
from dan.program.session import runtime_ports


@pytest.fixture
def repo_case(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args, data=None):
        return subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
            cwd=repo, input=data, check=True, capture_output=True,
        ).stdout.decode().strip()

    git("init", "-b", "main")
    git("commit", "--allow-empty", "-m", "base")
    git("branch", "zone/app")
    ports = landing_ports(Path(__file__).resolve().parents[3] / "bin", runtime=runtime_ports())
    ports.home = tmp_path
    team = SimpleNamespace(repo=repo, m={}, manifest=tmp_path / "team.toml", notify=lambda *args: None)
    return repo, ports, git, team


def test_squash_sources_stalled_process_group(repo_case, tmp_path, monkeypatch, capsys):
    repo, ports, git, team = repo_case
    tips = [f"{(1 << 156) + i:040x}" for i in range(2000)]
    assert len("\n".join(tips).encode()) > 65536
    git("checkout", "zone/app")
    git("commit", "--allow-empty", "-m", "squash\n\n" + "".join(f"Wuji-Squash-Of: {tip}\n" for tip in tips))
    assert git("log", "-1", "--format=%(trailers:key=Wuji-Squash-Of,valueonly)").split() == tips
    real_git = shutil.which("git")
    pids = tmp_path / "pids"
    wrapper = tmp_path / "git"
    wrapper.write_text(
        "#!/bin/sh\n"
        f'if [ "$1" != cat-file ]; then exec {shlex.quote(real_git)} "$@"; fi\n'
        "( trap '' PIPE; while :; do printf x 2>/dev/null; sleep 0.05; done ) &\n"
        f'printf "%s\\n%s\\n" "$$" "$!" > {shlex.quote(str(pids))}\n'
        "wait\n"
    )
    wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(commit_objects, "DEADLINE_S", 1)
    monkeypatch.setattr(commit_objects, "_BATCH_SIZE", len(tips))
    branch = "refs/heads/zone/app"
    errors = []

    def run():
        try:
            partners._squash_sources(ports, team, repo, branch)
        except BaseException as error:
            errors.append(error)

    def recorded():
        return [int(pid) for pid in pids.read_text().splitlines()] if pids.exists() else []

    def alive(pid):
        result = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
        return result.returncode == 0 and not result.stdout.strip().startswith("Z")

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        thread.join(6)
        assert not thread.is_alive(), "git cat-file did not return within the deadline and join bound"
        assert len(errors) == 1 and isinstance(errors[0], SystemExit) and errors[0].code == 1
        stderr = capsys.readouterr().err
        assert "git cat-file" in stderr and branch in stderr
        lines = fault_log_path(ports.home).read_text().splitlines()
        assert len(lines) == 1
        assert "git cat-file" in json.loads(lines[0])["reason"]
        assert len(recorded()) == 2
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and any(alive(pid) for pid in recorded()):
            time.sleep(0.05)
        remaining = [pid for pid in recorded() if alive(pid)]
        assert not remaining, f"git cat-file left processes alive: {remaining}"
    finally:
        for pid in recorded():
            try:
                group = os.getpgid(pid)
                if group != os.getpgrp():
                    os.killpg(group, signal.SIGKILL)
                else:
                    os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        thread.join(3)


def test_squash_sources_large_round_trip(repo_case, monkeypatch):
    repo, ports, git, team = repo_case
    base = git("rev-parse", "main")
    branch = "refs/heads/zone/app"

    def import_commits(messages, parent):
        records = []
        for mark, message in enumerate(messages, 1):
            records.append(
                f"commit {branch}\nmark :{mark}\nauthor Test <test@example.invalid> 1700000000 +0000\n"
                f"committer Test <test@example.invalid> 1700000000 +0000\ndata {len(message.encode())}\n"
                f"{message}from {parent}\n\n"
            )
            parent = f":{mark}"
        git("fast-import", data="".join(records).encode())

    import_commits([f"real {i}\n" for i in range(2000)], base)
    real_ids = git("rev-list", branch, "--not", "main").splitlines()
    assert len(real_ids) == 2000
    missing_ids = [f"{(1 << 156) + i:040x}" for i in range(2000)]
    tips = [*real_ids, *missing_ids]
    assert len("\n".join(tips).encode()) > 65536
    assert len("\n".join(f"{oid} commit" for oid in real_ids).encode()) > 65536
    import_commits([f"squash {i}\n\nWuji-Squash-Of: {tip}\n" for i, tip in enumerate(tips)], real_ids[0])
    monkeypatch.setattr(commit_objects, "_BATCH_SIZE", len(tips))

    assert partners._squash_sources(ports, team, repo, branch) == sorted(real_ids)
