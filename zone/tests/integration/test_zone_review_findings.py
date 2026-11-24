# These integration cases share the zone-tool loader fixture (this folder's conftest holds no fixtures: other
# lanes' tests share it); each runs real git in its own tmp_path.
import importlib.machinery
import importlib.util
import subprocess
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
def test_review_findings(tmp_path, module, review, expected, expected_security):
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "--allow-empty", "-m", "initial"],
        check=True,
        capture_output=True,
    )
    if review is not None:
        row = module.record_review(tmp_path, review, zone="zonetool", wo="agent-abc")
        assert row["security"] == expected_security
    assert module.review_findings(tmp_path) == expected


@pytest.mark.parametrize("folder_name", ["gone", "plain"])
def test_review_findings_without_repo(tmp_path, monkeypatch, module, folder_name):
    folder = tmp_path / folder_name
    if folder_name == "plain":
        folder.mkdir()
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
        assert subprocess.run(["git", "-C", str(folder), "rev-parse", "--git-dir"], capture_output=True).returncode != 0
    assert module.review_findings(folder) == []


def test_review_findings_missing_git(tmp_path, monkeypatch, module):
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    empty_path = tmp_path / "empty-path"
    empty_path.mkdir()
    monkeypatch.setenv("PATH", str(empty_path))
    with pytest.raises(FileNotFoundError):
        module.review_findings(tmp_path)


@pytest.mark.parametrize(
    "operation, content",
    [
        pytest.param("read", b"not json", id="read-invalid-json"),
        pytest.param("read", b"[]", id="read-not-object"),
        pytest.param("read", b'{"reviews": {}}', id="read-reviews-not-list"),
        pytest.param("read", b'{"reviews": [1]}', id="read-row-not-object"),
        pytest.param("read", b'{"reviews": [{"findings": [1]}]}', id="read-finding-not-object"),
        pytest.param("record", b"not json", id="record-invalid-json"),
        pytest.param("record", b"[]", id="record-not-object"),
    ],
)
def test_damaged_guard_file(tmp_path, module, operation, content):
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    git_dir = subprocess.check_output(["git", "-C", str(tmp_path), "rev-parse", "--absolute-git-dir"], text=True).strip()
    guard = Path(git_dir) / "codeteam-test-guards.json"
    guard.write_bytes(content)
    with pytest.raises(ValueError) as exc:
        if operation == "read":
            module.review_findings(tmp_path)
        else:
            module.record_review(tmp_path, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": []},
                                 zone="zonetool", wo="agent-abc")
    assert str(guard) in str(exc.value)
    if operation == "record":
        assert guard.read_bytes() == content
