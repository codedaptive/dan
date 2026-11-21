import os
import shlex
import subprocess
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
ROOT = Path(__file__).resolve().parents[4]
TOOL = ROOT / "bin" / "zone-tool"


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CODETEAM_", "HERDR_", "GIT_", "ZONE_"))
           and k not in ("GROUP", "MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES", "MAKEFILES", "DIR")}
    env.update(HOME=str(tmp_path), GIT_CEILING_DIRECTORIES=str(tmp_path), GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t", PYTHONDONTWRITEBYTECODE="1")
    for directory, contents in (("dirty", "LINT_ME\n"), ("clean", "fine\n"), ("later", "LINT_ME\n")):
        (root / directory).mkdir()
        (root / directory / "x.rs").write_text(contents)
    (root / "Makefile").write_text("check:\n\t@printf 'make check dir=%s\\n' \"$$DIR\"\n")
    linter = tmp_path / "linter"
    linter.write_text("#!/bin/sh\n"
                      "files=$(grep -rl LINT_ME \"$@\")\n"
                      "if [ -n \"$files\" ]; then\n"
                      "  echo 'warning: this looks wrong'\n"
                      "  printf '  --> %s:1:1\\n' \"$files\"\n"
                      "  exit 1\n"
                      "fi\n"
                      "exit 0\n")
    linter.chmod(0o755)
    for args in (("init", "-q"), ("add", "."), ("commit", "-qm", "initial")):
        subprocess.run(["git", *args], cwd=root, env=env, text=True, capture_output=True, check=True, timeout=300)
    return root, env, shlex.quote(str(linter))


def check(repo, directory, command):
    root, env, _ = repo
    run_env = dict(env, MAKEFILES=str(ROOT / "zone" / "zone.mk"), ZONE_TOOL=str(TOOL))
    if command is not None:
        run_env["ZONE_CHECK_CMD"] = command
    return subprocess.run(["make", "--no-print-directory", "zone-check", f"DIR={directory}"],
                          cwd=root, env=run_env, text=True, capture_output=True, timeout=300)


def test_dirty_directory_reports_finding_and_fails(repo):
    result = check(repo, "dirty", repo[2])
    assert result.returncode != 0
    assert "warning: this looks wrong" in result.stdout
    assert "--> dirty/x.rs:1:1" in result.stdout
    assert "zone-check: FAILS" in result.stdout


def test_clean_directory_passes(repo):
    result = check(repo, "clean", repo[2])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "zone-check: clean" in result.stdout


def test_zone_test_one_refuses_linter_finding(repo, tmp_path):
    root, env, linter = repo
    run_env = dict(env, MAKEFILES=str(ROOT / "zone" / "zone.mk"), ZONE_TOOL=str(TOOL),
                   ZONE_CHECK_CMD=linter, CODETEAM_QUEUE_DIR=str(tmp_path / "queue"),
                   ZONE_TEST_ONE_CMD="true", ZONE_JOB_WAIT="0")
    run_env.pop("BASH_DEFAULT_TIMEOUT_MS", None)
    result = subprocess.run(["make", "--no-print-directory", "zone-test-one", "DIR=dirty"],
                            cwd=root, env=run_env, text=True, capture_output=True, timeout=300)
    assert result.returncode != 0, result.stdout + result.stderr
    assert "Error 5" in result.stderr
    assert "REFUSED" in result.stdout
    assert "warning: this looks wrong" in result.stdout
    assert "--> dirty/x.rs:1:1" in result.stdout


def test_changing_command_rechecks_unchanged_tree(repo):
    first = check(repo, "later", "true")
    assert first.returncode == 0, first.stdout + first.stderr
    assert "zone-check: clean" in first.stdout
    second = check(repo, "later", repo[2])
    assert second.returncode != 0, second.stdout + second.stderr
    assert "warning: this looks wrong" in second.stdout
    assert "--> later/x.rs:1:1" in second.stdout
    assert "zone-check: FAILS" in second.stdout


def test_without_linter_uses_make_check(repo):
    result = check(repo, "dirty", None)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "make check dir=dirty" in result.stdout
    assert "zone-check: clean (make --no-print-directory check)" in result.stdout
