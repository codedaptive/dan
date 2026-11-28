# The single review-record table covers both reviewers' verdict and finding formats.
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / "share/claude-hooks/review-record.py"


@pytest.fixture(scope="module")
def review_repo(tmp_path_factory):
    """(folder, git_dir, env): one git repo for the module, named agent-review-record because the hook derives the
    wo from the folder name, and the hook's env with HOME in the module's tmp folder."""
    base = tmp_path_factory.mktemp("review-record")
    home, xdg, template = base / "home", base / "xdg", base / "template"
    for path in (home, xdg, template):
        path.mkdir()
    # pinned_git's isolation, built here because pinned_git is function-scoped: no user or system git setup.
    git_env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    git_env.update(
        HOME=str(home), XDG_CONFIG_HOME=str(xdg), GIT_CONFIG_NOSYSTEM="1", GIT_TEMPLATE_DIR=str(template),
        GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid",
    )
    folder = base / "agent-review-record"
    subprocess.run(["git", "init", str(folder)], cwd=base, check=True, timeout=30, capture_output=True, env=git_env)
    git_dir = Path(subprocess.run(
        ["git", "rev-parse", "--absolute-git-dir"], cwd=folder, check=True, timeout=30, capture_output=True,
        env=git_env, text=True,
    ).stdout.strip())
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update(CODETEAM_SESSION="hooks", HOME=str(home))
    return folder, git_dir, env


@pytest.fixture
def review_case(review_repo):
    """review_repo with the guard file and its lock gone, as a case or the hook may have left them."""
    _, git_dir, _ = review_repo
    for name in ("codeteam-test-guards.json", "codeteam-test-guards.json.lock"):
        (git_dir / name).unlink(missing_ok=True)
    return review_repo


@pytest.mark.parametrize(
    "reviewer, tool, response, damaged, verdict, expected, text_checks",
    [
        pytest.param(
            "change-reviewer", "Agent",
            "FAIL\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            False, "FAIL",
            [{"where": "share/x.py:12", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [("share/x.py:12 Secret is exposed.", None, [], [])],
            id="change-reviewer-fail",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            {"content": [{"type": "text", "text":
                "FINDINGS\n\nFinding 1. `share/x.py:12`, severity 1, `Reason: code-wrong`, Kind: security.\n"
                "The token is logged.\n\nChecks: interface ok"}]},
            False, "FAIL",
            [{"where": "share/x.py:12", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [(None, "The token is logged.", [], ["kind:", "severity", "reason:"])],
            id="spec-guard-findings",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            "FINDINGS\n\nshare/x.py:12, severity 1, Kind: security\nReason: code-wrong\n"
            "The token is logged.\n\nChecks: interface ok",
            False, "FAIL",
            [{"where": "share/x.py:12", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [(None, "The token is logged.", [], ["kind:", "severity", "reason:"])],
            id="spec-guard-multiline",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            "FINDINGS\n\nshare/a.py:1, severity 2\nReason: evidence-missing\nAssertion is weak.\n"
            "share/b.py:2, severity 1, Kind: security\nReason: code-wrong\nBreaks X.\n\nChecks: interface ok\n\n"
            "Radius: nothing reached.",
            False, "FAIL",
            [
                {"where": "share/a.py:1", "kind": None, "severity": 2,
                 "reason": "evidence-missing", "owner": "hooks", "wo": "agent-review-record"},
                {"where": "share/b.py:2", "kind": "security", "severity": 1,
                 "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"},
            ],
            [(None, "Assertion is weak.", ["Breaks X."], ["reason:"]),
             (None, "Breaks X.", ["Assertion is weak.", "Radius"], ["reason:"])],
            id="spec-guard-two-entries",
        ),
        pytest.param(
            "change-reviewer", "Agent",
            "FAIL\n\n**share/a.py:1** Secret is exposed.\n**Reason:** code-wrong\n**Kind:** security\n**Severity:** 1\n"
            "share/b.py:2 `*args` is weak.\n`Reason:` evidence-missing",
            False, "FAIL",
            [
                {"where": "share/a.py:1", "kind": "security", "severity": 1,
                 "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"},
                {"where": "share/b.py:2", "kind": None, "severity": None,
                 "reason": "evidence-missing", "owner": "hooks", "wo": "agent-review-record"},
            ],
            [("**share/a.py:1** Secret is exposed.", None, [], []),
             ("share/b.py:2 `*args` is weak.", None, [], [])],
            id="marked-up-labels",
        ),
        pytest.param("change-reviewer", "Agent", "PASS\nReasons: none\nChecks: ok",
                     False, "PASS", [], [], id="change-reviewer-pass"),
        pytest.param("change-reviewer", "Agent", "PASS WITH FINDINGS\n\nshare/x.py:3 Nit.\nReason: comment-false",
                     False, "PASS", [], [], id="change-reviewer-pass-with-findings"),
        pytest.param("spec-guard-check", "Task", "CLEAR\n\nChecks: interface ok",
                     False, "PASS", [], [], id="spec-guard-clear"),
        pytest.param(
            "change-reviewer", "Agent",
            "PASS WITH FINDINGS\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 2",
            False, "PASS",
            [{"where": "share/x.py:12", "kind": "security", "severity": 2,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [("share/x.py:12 Secret is exposed.", None, [], [])], id="change-reviewer-pass-security",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            "CLEAR\n\nshare/x.py:12, severity 1, Kind: security\nReason: code-wrong\n"
            "The token is logged.\n\nChecks: interface ok",
            False, "PASS",
            [{"where": "share/x.py:12", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [(None, "The token is logged.", [], [])], id="spec-guard-clear-security",
        ),
        pytest.param(
            "change-reviewer", "Agent",
            "PASS WITH FINDINGS\n\nshare/a.py:1 Nit.\nReason: comment-false\n"
            "share/b.py:2 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            False, "PASS",
            [{"where": "share/b.py:2", "kind": "security", "severity": 1,
              "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record"}],
            [("share/b.py:2 Secret is exposed.", None, [], [])], id="change-reviewer-pass-mixed",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            "CLEAR\n\nshare/x.py:4, severity 3\nReason: comment-false\nWording.\n\nChecks: interface ok",
            False, "PASS", [], [], id="spec-guard-clear-other",
        ),
        pytest.param(
            "change-reviewer", "Agent",
            "FAIL\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            True, "FAIL", [], [], id="damaged-guard",
        ),
    ],
)
def test_review_record(review_case, monkeypatch, reviewer, tool, response, damaged, verdict, expected, text_checks):
    folder, git_dir, env = review_case
    # The in-process zone_tool below runs git in this process's environment: the outer run's CODETEAM_, CT_, GIT_ and
    # PYTHON variables are removed from it first.
    for key in os.environ:
        if key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON")):
            monkeypatch.delenv(key)
    guard = git_dir / "codeteam-test-guards.json"
    if damaged:
        guard.write_bytes(b"{not json")
    payload = {
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {"subagent_type": reviewer, "prompt": "Unit: review-unit"},
        "tool_response": response,
        "cwd": str(folder),
    }
    result = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(payload), text=True,
        capture_output=True, env=env, check=False,
    )
    if damaged:
        assert guard.read_bytes() == b"{not json"
        assert result.returncode == 0
        output = json.loads(result.stdout)["hookSpecificOutput"]
        assert output["hookEventName"] == "PostToolUse"
        assert "review not recorded" in output["additionalContext"]
        return

    loader = importlib.machinery.SourceFileLoader("zone_tool", str(ROOT / "bin/zone-tool"))
    spec = importlib.util.spec_from_loader("zone_tool", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    findings = module.review_findings(folder)
    assert [{key: finding[key] for key in ("where", "kind", "severity", "reason", "owner", "wo")}
            for finding in findings] == expected
    for finding, (exact, contains, excluded, excluded_lower) in zip(findings, text_checks, strict=True):
        text = finding["text"]
        if exact is not None:
            assert text == exact
        if contains is not None:
            assert contains in text
        for fragment in excluded:
            assert fragment not in text
        for fragment in excluded_lower:
            assert fragment not in text.lower()
    reviews = json.loads(guard.read_text())["reviews"]
    assert len(reviews) == 1
    assert reviews[0]["verdict"] == verdict
    # A row is security only when it has findings and all are security findings.
    assert reviews[0]["security"] is (bool(expected) and all(f["kind"] == "security" for f in expected))
    assert reviews[0]["unit"] == "review-unit"
    assert result.returncode == 0
