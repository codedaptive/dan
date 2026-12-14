"""Git diagnostics, concurrent writers and native lock and symlink behavior."""
import os
import shlex
import subprocess
import sys

import pytest


@pytest.mark.parametrize("folder_name", ["gone", "plain"])
def test_review_findings_without_repo(tmp_path, monkeypatch, module, folder_name):
    folder = tmp_path / folder_name
    if folder_name == "plain":
        folder.mkdir()
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
        assert subprocess.run(["git", "-C", str(folder), "rev-parse", "--git-dir"], capture_output=True).returncode != 0
    assert module.review_findings(folder) == []


def test_review_findings_missing_git(tmp_path, repo, monkeypatch, module):
    empty_path = tmp_path / "empty-path"
    empty_path.mkdir()
    monkeypatch.setenv("PATH", str(empty_path))
    with pytest.raises(FileNotFoundError):
        module.review_findings(repo)


def test_concurrent_review_writers(repo, module, writer_script):
    writers = [subprocess.Popen(
        [sys.executable, str(writer_script), module.__file__, str(repo), str(writer), "50"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    ) for writer in range(2)]
    try:
        for process in writers:
            assert process.stdout.readline().strip() == "ready"
        for process in writers:
            process.stdin.write("go\n")
            process.stdin.flush()
        results = [process.communicate() for process in writers]
        assert [process.returncode for process in writers] == [0, 0], results
    finally:
        for process in writers:
            if process.poll() is None:
                process.kill()
                process.communicate()
    assert sorted(finding["where"] for finding in module.review_findings(repo)) == sorted(
        f"{writer}-{i}" for writer in range(2) for i in range(50)
    )


def test_review_writer_avoids_fixed_temp_symlink(tmp_path, repo, module):
    victim = tmp_path / "victim"
    victim.write_text("untouched")
    (repo / ".git" / "codeteam-test-guards.tmp").symlink_to(victim)
    module.record_review(repo, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": [
        {"where": "symlink-finding", "reason": "code-wrong", "text": "symlink-finding"}
    ]}, zone="zonetool", wo="agent-abc")
    assert victim.read_text() == "untouched"
    guard = repo / ".git" / "codeteam-test-guards.json"
    assert guard.is_file() and not guard.is_symlink()
    assert [finding["where"] for finding in module.review_findings(repo)] == ["symlink-finding"]


def test_review_writer_rejects_lock_symlink(tmp_path, repo, module):
    victim = tmp_path / "missing-victim"
    (repo / ".git" / "codeteam-test-guards.json.lock").symlink_to(victim)
    with pytest.raises(OSError):
        module.record_review(repo, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": []},
                             zone="zonetool", wo="agent-abc")
    assert not victim.exists()


def test_review_writer_uses_unique_temps(repo, module, opened_tmp_writes):
    opened = opened_tmp_writes
    for _ in range(2):
        module.record_review(repo, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": []},
                             zone="zonetool", wo="agent-abc")
    assert len(opened) == 2
    assert len(set(opened)) == 2
    assert repo / ".git" / "codeteam-test-guards.tmp" not in opened


def test_review_recorded_during_check_survives(repo, module, writer_script):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "ZONE_", "HERDR_")) and key != "GROUP"}
    env["ZONE_CHECK_CMD"] = shlex.join([sys.executable, str(writer_script), module.__file__, str(repo), "check", "1"])
    result = subprocess.run([module.__file__, "check", "scope"], cwd=repo, env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert [finding["where"] for finding in module.review_findings(repo)] == ["check-0"]
