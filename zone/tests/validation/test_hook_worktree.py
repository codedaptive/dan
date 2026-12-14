"""The kernel lock must outlive the hook and follow the detached make's parent."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest


def test_detached_warm(tmp_path):
    hook = Path(__file__).resolve().parents[3] / "share/claude-hooks/worktree-create.py"
    repo = tmp_path / "devlop/team-x/workcrews/A/repo"
    repo.mkdir(parents=True)
    env = dict(HOME=str(tmp_path), PATH=os.defpath, GIT_CONFIG_NOSYSTEM="1", CODETEAM_MANIFEST="",
               CODETEAM_WARM="1", CODETEAM_SESSION="s1", PROBE=str(tmp_path / "probe"), PYTHONPATH=str(tmp_path))
    # Observe the parent at the actual make launch. Sandboxed validation cannot use ps.
    (tmp_path / "sitecustomize.py").write_text(
        "import os, sys\n"
        "def observe(event, args):\n"
        "    if event == 'subprocess.Popen' and args[0] == 'make':\n"
        "        with open(os.environ['PROBE'] + '.parent', 'w') as out: print(os.getpid(), file=out)\n"
        "sys.addaudithook(observe)\n")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True).strip()

    git("init", "-q")
    (repo / "Makefile").write_text(
        "SHELL := /bin/bash\n"
        "warm:\n"
        '\t@echo $$PPID > "$$PROBE"\n'
        '\t@for i in {1..300}; do if test -f "$$PROBE.release"; then echo released; exit 0; fi; '
        'sleep 0.1; done; exit 1\n')
    git("add", "Makefile")
    git("-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit", "-qm", "base")
    start = time.time()
    run = subprocess.run([sys.executable, hook], input='{"name":"sample"}', cwd=repo, env=env,
                         capture_output=True, text=True, timeout=15)
    end = time.time()
    probe = tmp_path / "probe"
    dest = repo.parent / "requests/sample"
    try:
        assert run.returncode == 0 and run.stderr == ""
        assert run.stdout == f"{dest}\n" and dest.is_dir()
        lock = repo / ".git/worktrees/sample/codeteam-warm.lock"
        line, = lock.read_text().splitlines()
        holder = json.loads(line)
        deadline = time.monotonic() + 15
        while (not probe.exists() or not probe.stat().st_size) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert type(holder["since"]) is int and start - 1 <= holder["since"] <= end + 1
        assert holder == dict(session="s1", pid=int((tmp_path / "probe.parent").read_text()), tool="warm", team="team-x",
                              worktree=str(dest), since=holder["since"])
        os.kill(holder["pid"], 0)
        os.kill(int(probe.read_text()), 0)
        with lock.open("r+") as stream, pytest.raises(BlockingIOError):
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        (tmp_path / "probe.release").touch()
    with lock.open("r+") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
    assert (dest.parent / "warm-sample.log").read_text().endswith("released\nwarm ended: 0\n")
    assert {line[9:] for line in git("worktree", "list", "--porcelain").splitlines()
            if line.startswith("worktree ")} == {str(repo), str(dest)}
