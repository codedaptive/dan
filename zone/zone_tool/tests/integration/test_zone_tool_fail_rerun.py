"""Cached test outcomes exercised through zone-tool in a scratch repository."""
import hashlib
import json
import os
import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only",
)
@pytest.mark.parametrize("key,result,has_failure,unlocked,tail,answers", [
    pytest.param("one pk/A/test_a.py", "FAIL", True, False, "FAIL pk/A/test_a.py (exit 1)", False, id="failing-file"),
    pytest.param("one pk/A pytest-addopts=-k x", "FAIL", True, False, "FAIL pk/A/test_a.py (exit 1)", False, id="failing-filter"),
    pytest.param("one pk/A/test_a.py", "PASS", True, False, "FAIL pk/A/test_a.py (exit 1)", True, id="passing-file"),
    pytest.param("suite", "FAIL", True, False, "FAIL pk/A/test_a.py (exit 1)", True, id="failing-suite"),
    pytest.param("one pk/A", "FAIL", True, False, "FAIL pk/A/test_a.py (exit 1)", True, id="locked-whole"),
    pytest.param("one pk/A", "FAIL", True, True, "FAIL pk/A/test_a.py (exit 1)", False, id="unlocked-whole"),
    pytest.param("one pk/A", "FAIL", False, False, "FAIL pk/A/test_a.py (exit 1)", False, id="deleted-failure"),
    pytest.param("one pk/A", "FAIL", True, False, "boom", False, id="unnamed-whole"),
    pytest.param("k", "NO TESTS", False, False, "FAIL pk/A/test_a.py (exit 1)", False, id="no-tests"),
])
def test_cached_record_answers_or_runs(cli_repo, key, result, has_failure, unlocked, tail, answers):
    root, _, tool, _ = cli_repo
    if not has_failure:
        (root / "pk/A/test_a.py").unlink()
    options = ("--salt", "salt", "--scope", "pk/A") if result != "NO TESTS" else ()
    args = ("test", "--cached", "--key", key, *options, "--", "sh", "-c", "echo command-ran")
    first = tool(*args)
    assert first.returncode == 0, first.stderr
    record = next(root.glob(".test-record-*.json"))
    data = json.loads(record.read_text())
    data.update(result=result, exit=1 if result == "FAIL" else 0,
                time="2026-11-06T10:00:00+00:00", tail=[tail], failing_files=[] if tail == "boom" else ["pk/A/test_a.py"])
    record.write_text(json.dumps(data))
    if unlocked:
        narrow = "one pk/A/test_a.py"
        path = root / (".test-record-" + hashlib.sha256(narrow.encode()).hexdigest()[:12] + ".json")
        path.write_text(json.dumps({"key": narrow, "result": "PASS", "time": "2026-11-06T10:05:00+00:00"}))
    answer = tool(*args)
    assert answer.returncode == (1 if answers and result == "FAIL" else 0), answer.stderr
    assert ("already recorded" in answer.stdout) == answers
    assert ("command-ran" in answer.stdout.splitlines()) != answers


@pytest.mark.parametrize("group,same_code,expected", [
    pytest.param("integration", True, "integration", id="integration-same-code"),
    pytest.param("integration", False, "integration", id="integration-scope-hit"),
    pytest.param(None, True, "unit", id="unit"),
])
def test_cached_record_group_is_logged_and_relabelled(cli_repo, group, same_code, expected):
    root, _, tool, git = cli_repo
    key = "one pk/A group=integration" if group else "one pk/A"
    args = ("test", "--cached", "--key", key, "--scope", "pk/A", "--", "sh", "-c", "echo command-ran")
    first = tool(*args)
    assert first.returncode == 0, first.stderr
    record = next(root.glob(".test-record-*.json"))
    assert json.loads(record.read_text())["group"] == "unit"
    if not same_code:
        (root / "pk/B/test_b.py").write_text("changed\n")
        git("add", "pk/B/test_b.py")
        git("commit", "-qm", "other scope")
    answer = tool(*args, group=group)
    assert answer.returncode == 0, answer.stderr
    assert "already recorded" in answer.stdout
    assert json.loads(record.read_text())["group"] == expected
    entries = [json.loads(line) for line in (root / ".git/zone-test-commits.jsonl").read_text().splitlines()]
    assert entries[-1]["answered"] is True
    assert entries[-1]["group"] == expected
