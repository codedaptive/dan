#!/opt/homebrew/bin/python3 -u
"""The real land-check starts the suite with SIGINT, SIGPIPE and SIGXFSZ at their defaults, as in a plain run."""
import hashlib
import importlib
import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

setup = importlib.import_module("land-v55-setup")


def test_land_check_suite_child_signals(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    env = setup.environment(home, **setup.COMMITTER)
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git(repo, "init", "-q", "-b", "main", env=env)
    quiet_seed(repo)
    (repo / "seed").write_text("seed\n")
    setup.git(repo, "add", "seed", env=env)
    setup.git(repo, "commit", "-qm", "base", env=env)
    commit = setup.git(repo, "rev-parse", "HEAD", env=env).stdout.strip()
    cl = setup.load_entry("cl_sigint", run=None, env=env, clear=True, register=True)
    (repo / ".git" / "land-check").write_text(cl.REMOTE_CHECK)
    sigint = tmp_path / "sigint"
    sigpipe = tmp_path / "sigpipe"
    sigxfsz = tmp_path / "sigxfsz"
    output = tmp_path / "limited-output"
    suite = ("python3 -c 'import signal; print(signal.getsignal(signal.SIGINT) is not signal.SIG_IGN)' "
             f"> {shlex.quote(str(sigint))}; "
             f"yes 2> {shlex.quote(str(sigpipe))} | head -n 1 > /dev/null; "
             f"(ulimit -f 1; dd if=/dev/zero of={shlex.quote(str(output))} bs=1024 count=8 2>/dev/null); "
             f"echo $? > {shlex.quote(str(sigxfsz))}")
    want = hashlib.sha1(b"").hexdigest()[:16]
    result = subprocess.run(["sh", ".git/land-check", commit, suite, "true", want], cwd=repo,
                            capture_output=True, text=True, env=env, timeout=120)
    row = json.loads(result.stdout.strip().splitlines()[-1])
    assert row["result"] == "pass", (row, result.stderr)
    assert sigint.read_text().strip() == "True", "suite child inherited SIGINT ignored"
    assert sigpipe.read_text() == "", "suite child did not inherit plain-run SIGPIPE behaviour"
    assert sigxfsz.read_text().strip() == "153", "suite child inherited SIGXFSZ ignored"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
