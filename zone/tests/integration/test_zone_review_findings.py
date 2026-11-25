# These integration cases share the fixtures defined here: the zone-tool loader, a git repo and the writer script (this
# folder's conftest holds no fixtures: other lanes' tests share it); each uses its own tmp_path, and repo uses real git.
import importlib.machinery
import importlib.util
import os
import select
import shlex
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def module():
    loader = importlib.machinery.SourceFileLoader(
        "zone_tool", str(Path(__file__).resolve().parents[3] / "bin" / "zone-tool")
    )
    spec = importlib.util.spec_from_loader("zone_tool", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    templates = tmp_path / "templates"
    templates.mkdir()
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TEMPLATE_DIR", str(templates))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("HOME", str(tmp_path))
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True, timeout=300)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "--allow-empty", "-m", "initial"],
        check=True, capture_output=True, timeout=300,
    )
    return repo


@pytest.fixture
def writer_script(tmp_path):
    script = tmp_path / "writer.py"
    script.write_text('''\
import importlib.machinery
import importlib.util
import sys

loader = importlib.machinery.SourceFileLoader("zone_tool_entry", sys.argv[1])
module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(module)
repo, writer, count = sys.argv[2:5]
if writer != "check":
    print("ready", flush=True)
    sys.stdin.readline()
for i in range(int(count)):
    where = f"{writer}-{i}"
    module.record_review(repo, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": [
        {"where": where, "reason": "code-wrong", "text": where}
    ]}, zone="zonetool", wo="agent-abc")
''')
    return script


@pytest.mark.parametrize(
    "review, expected, expected_security",
    [
        pytest.param(
            {
                "unit": "review-unit",
                "review": "counted",
                "verdict": "FAIL",
                "findings": [
                    {
                        "where": "bin/zone-tool:12",
                        "reason": "code-wrong",
                        "kind": "security",
                        "severity": 2,
                        "text": "Security finding",
                    },
                    {
                        "where": "zone/zone_tool/x.py:3",
                        "reason": "comment-false",
                        "kind": None,
                        "severity": None,
                        "text": "False comment",
                    },
                ],
            },
            [
                {
                    "where": "bin/zone-tool:12",
                    "severity": 2,
                    "owner": "zonetool",
                    "text": "Security finding",
                    "wo": "agent-abc",
                    "kind": "security",
                    "reason": "code-wrong",
                },
                {
                    "where": "zone/zone_tool/x.py:3",
                    "severity": None,
                    "owner": "zonetool",
                    "text": "False comment",
                    "wo": "agent-abc",
                    "kind": None,
                    "reason": "comment-false",
                },
            ],
            False,
            id="recorded-review",
        ),
        pytest.param(
            {
                "unit": "review-unit",
                "review": "counted",
                "verdict": "FAIL",
                "findings": [
                    {
                        "where": "bin/zone-tool:7",
                        "reason": "code-wrong",
                        "kind": "security",
                        "severity": 1,
                        "text": "Secret in log",
                    },
                ],
            },
            [
                {
                    "where": "bin/zone-tool:7",
                    "severity": 1,
                    "owner": "zonetool",
                    "text": "Secret in log",
                    "wo": "agent-abc",
                    "kind": "security",
                    "reason": "code-wrong",
                },
            ],
            True,
            id="security-only-review",
        ),
        pytest.param(None, [], None, id="no-review"),
    ],
)
def test_review_findings(repo, module, review, expected, expected_security):
    if review is not None:
        row = module.record_review(repo, review, zone="zonetool", wo="agent-abc")
        assert row["security"] == expected_security
    assert module.review_findings(repo) == expected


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


@pytest.mark.parametrize(
    "operation, content",
    [
        pytest.param("read", b"not json", id="read-invalid-json"),
        pytest.param("read", b"\xff\xfe{}", id="read-not-utf8"),
        pytest.param("read", b"[]", id="read-not-object"),
        pytest.param("read", b'{"reviews": {}}', id="read-reviews-not-list"),
        pytest.param("read", b'{"reviews": [1]}', id="read-row-not-object"),
        pytest.param("read", b'{"reviews": [{"findings": [1]}]}', id="read-finding-not-object"),
        pytest.param("record", b"not json", id="record-invalid-json"),
        pytest.param("record", b"\xff\xfe{}", id="record-not-utf8"),
        pytest.param("record", b"[]", id="record-not-object"),
        pytest.param("grant", b"not json", id="grant-invalid-json"),
        pytest.param("grant", b"[]", id="grant-not-object"),
        pytest.param("check", b"not json", id="check-invalid-json"),
        pytest.param("check", b"[]", id="check-not-object"),
        pytest.param("guard-run", b"not json", id="guard-run-invalid-json"),
        pytest.param("guard-run", b"[]", id="guard-run-not-object"),
    ],
)
def test_damaged_guard_file(tmp_path, repo, module, monkeypatch, operation, content):
    marker = tmp_path / "check-ran"
    if operation in ("check", "guard-run"):
        monkeypatch.chdir(repo)
        monkeypatch.setenv("ZONE_CHECK", "1")
        monkeypatch.setenv("ZONE_CHECK_CMD", f"printf ran > {shlex.quote(str(marker))}; :")
        monkeypatch.delenv("CODETEAM_BUILDQ_TICKET", raising=False)
        monkeypatch.delenv("CODETEAM_LANDING", raising=False)
    git_dir = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "--absolute-git-dir"], text=True, timeout=300).strip()
    guard = Path(git_dir) / "codeteam-test-guards.json"
    guard.write_bytes(content)
    with pytest.raises(ValueError) as exc:
        if operation == "read":
            module.review_findings(repo)
        elif operation == "record":
            module.record_review(repo, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": []},
                                 zone="zonetool", wo="agent-abc")
        elif operation == "grant":
            module.cmd_grant([str(repo), "one zone", "--reason", "rework"])
        elif operation == "check":
            module.cmd_check(["zone"])
        else:
            from zone_tool.guard_run import guard_run
            guard_run(repo, "one zone", "tree", False)
    assert str(guard) in str(exc.value)
    if operation != "read":
        assert guard.read_bytes() == content
    if operation in ("check", "guard-run"):
        assert not marker.exists()


def test_concurrent_review_writers(repo, module, writer_script):
    writers = [subprocess.Popen(
        [sys.executable, str(writer_script), module.__file__, str(repo), str(writer), "50"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    ) for writer in range(2)]
    try:
        for process in writers:
            assert select.select([process.stdout], [], [], 300)[0], "writer did not become ready"
            assert process.stdout.readline().strip() == "ready"
        for process in writers:
            process.stdin.write("go\n")
            process.stdin.flush()
        results = [process.communicate(timeout=300) for process in writers]
        assert [process.returncode for process in writers] == [0, 0], results
    finally:
        for process in writers:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=300)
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


def test_review_writer_uses_unique_temps(repo, module, monkeypatch):
    opened = []
    real_open = os.open

    def recording_open(path, flags, *args, **kwargs):
        fd = real_open(path, flags, *args, **kwargs)
        path = Path(path)
        if path.parent == repo / ".git" and path.name.endswith(".tmp") and flags & (os.O_WRONLY | os.O_RDWR):
            opened.append(path)
        return fd

    monkeypatch.setattr(os, "open", recording_open)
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
                            capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert [finding["where"] for finding in module.review_findings(repo)] == ["check-0"]
