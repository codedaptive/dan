"""Real zone-tool test records in an isolated scratch repository."""
import json
import os
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
TOOL = Path(__file__).resolve().parents[3] / "bin" / "zone-tool"


@pytest.fixture
def repo(tmp_path):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CODETEAM_", "HERDR_", "GIT_", "ZONE_")) and k != "GROUP"}
    stub = tmp_path / "stub"
    stub.mkdir()
    (stub / "tmutil").write_text("#!/bin/sh\nexit 0\n")
    (stub / "tmutil").chmod(0o755)
    env.update(HOME=str(tmp_path), PATH=f"{stub}{os.pathsep}{env['PATH']}",
               CODETEAM_QUEUE_DIR=str(tmp_path / "queue"), CODETEAM_BUILDQ="/nonexistent",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    root = tmp_path / "repo"
    root.mkdir()
    for args in (["init", "-q"], ["commit", "--allow-empty", "-qm", "initial"]):
        subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True)
    return root, env


def run_and_record(repo, command):
    root, env = repo
    run = subprocess.run([str(TOOL), "test", "--key", "k", "--", "sh", "-c", command],
                         cwd=root, env=env, text=True, capture_output=True)
    return run, json.loads(next(root.glob(".test-record-*.json")).read_text())


def test_test_one_empty_records_no_tests_with_zero_exit(repo):
    run, record = run_and_record(repo, 'echo "test-one: x: no tests"')
    assert run.returncode == 0, run.stderr
    assert (record["result"], record["exit"]) == ("NO TESTS", 0)


def test_cargo_nonzero_count_records_pass(repo):
    run, record = run_and_record(repo, 'echo "test result: ok. 2 passed; 0 failed"')
    assert run.returncode == 0, run.stderr
    assert (record["result"], record["exit"]) == ("PASS", 0)


def test_empty_detection_reads_full_log_not_tail(repo):
    run, record = run_and_record(repo, 'echo "test-one: x: no tests"; i=0; while [ "$i" -lt 100 ]; do echo noise; i=$((i+1)); done')
    assert run.returncode == 0, run.stderr
    assert (record["result"], record["exit"]) == ("NO TESTS", 0)


def test_nonzero_exit_remains_failure_even_with_empty_output_marker(repo):
    run, record = run_and_record(repo, 'echo "test-one: x: no tests"; exit 7')
    assert run.returncode == 7
    assert (record["result"], record["exit"]) == ("FAIL", 7)
