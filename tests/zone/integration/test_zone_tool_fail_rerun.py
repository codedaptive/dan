# codechi:test zit
"""Cached test outcomes exercised through zone-tool in a scratch repository."""
import hashlib
import json

import pytest
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_run import cmd_test
from dan.zone.record_path import record_path

TAIL = "FAIL pk/A/test_a.py (exit 1)"


@pytest.mark.parametrize("key,result,has_failure,unlocked,tail,answers", [
    pytest.param("one pk/A/test_a.py", "FAIL", True, False, TAIL, False, id="failing-file"),
    pytest.param("one pk/A pytest-addopts=-k x", "FAIL", True, False, TAIL, False, id="failing-filter"),
    pytest.param("one pk/A/test_a.py", "PASS", True, False, TAIL, True, id="passing-file"),
    pytest.param("suite", "FAIL", True, False, TAIL, True, id="failing-suite"),
    pytest.param("one pk/A", "FAIL", True, False, TAIL, True, id="locked-whole"),
    pytest.param("one pk/A", "FAIL", True, True, TAIL, False, id="unlocked-whole"),
    pytest.param("one pk/A", "FAIL", False, False, TAIL, False, id="deleted-failure"),
    # A whole FAIL that names no existing path under DIR does not lock, so it never answers a whole rerun.
    pytest.param("one pk/A", "FAIL", True, False, "boom", False, id="unnamed-whole"),
    pytest.param("k", "NO TESTS", False, False, TAIL, False, id="no-tests"),
])
def test_cached_record_answers_or_runs(checkout, key, result, has_failure, unlocked, tail, answers):
    root = checkout.root
    if not has_failure:
        checkout.remove("pk/A/test_a.py")
    options = ("--salt", "salt", "--scope", "pk/A") if result != "NO TESTS" else ()
    args = (cmd_test, "--cached", "--key", key, *options, "--", "sh", "-c", "echo command-ran")
    first = checkout.run(*args)
    assert first.returncode == 0, first.stderr
    record = record_path(root, key)
    data = json.loads(checkout.files.read_text(record))
    data.update(result=result, exit=1 if result == "FAIL" else 0,
                time="2026-11-06T10:00:00+00:00", tail=[tail])
    checkout.files.write_atomic(record, json.dumps(data))
    if unlocked:
        narrow = "one pk/A/test_a.py"
        path = root / (".test-record-" + hashlib.sha256(narrow.encode()).hexdigest()[:12] + ".json")
        checkout.files.write_atomic(path, json.dumps({"key": narrow, "result": "PASS", "time": "2026-11-06T10:05:00+00:00"}))
    answer = checkout.run(*args)
    assert answer.returncode == (1 if answers and result == "FAIL" else 0), answer.stderr
    assert ("already recorded" in answer.stdout) == answers
    if answers:
        assert f"zone-test: {result} at 10:00 already recorded" in answer.stdout
    assert ("command-ran" in answer.stdout.splitlines()) != answers


def test_refused_whole_record_does_not_lock_job_submit(runner):
    checkout = runner.repo
    checkout.write("pkg/test_a.py", "test\n")
    key = "one pkg"
    checkout.files.write_atomic(record_path(checkout.root, key), json.dumps({
        "key": key, "result": "REFUSED", "exit": 5,
        "time": "2026-11-06T10:00:00+00:00", "tail": ["FAIL pkg/test_a.py (exit 1)"],
    }))
    submitted = checkout.run(cmd_job_submit, "--key", key, "--scope", "pkg", "--", "true")
    assert submitted.returncode == 0, submitted.stdout + submitted.stderr
    assert len(runner.jobs()) == 1


@pytest.mark.parametrize("group,same_code,expected", [
    pytest.param("integration", True, "integration", id="integration-same-code"),
    pytest.param("integration", False, "integration", id="integration-scope-hit"),
    pytest.param(None, True, "unit", id="unit"),
])
def test_cached_record_group_is_logged_and_relabelled(checkout, group, same_code, expected):
    root = checkout.root
    key = "one pk/A group=integration" if group else "one pk/A"
    args = (cmd_test, "--cached", "--key", key, "--scope", "pk/A", "--", "sh", "-c", "echo command-ran")
    first = checkout.run(*args)
    assert first.returncode == 0, first.stderr
    record = record_path(root, key)
    inode = checkout.files.info(record).inode
    assert json.loads(checkout.files.read_text(record))["group"] == "unit"
    if not same_code:
        checkout.write("pk/B/test_b.py", "changed\n")
        checkout.git.stage(checkout.repo)
        checkout.git.commit(checkout.repo, "other scope")
    answer = checkout.run(*args, group=group)
    assert answer.returncode == 0, answer.stderr
    assert "already recorded" in answer.stdout
    assert checkout.files.info(record).inode == inode
    assert json.loads(checkout.files.read_text(record))["group"] == expected
    entries = [json.loads(line) for line in checkout.read(".git/zone-test-commits.jsonl").splitlines()]
    assert entries[-1]["answered"] is True
    assert entries[-1]["group"] == expected
