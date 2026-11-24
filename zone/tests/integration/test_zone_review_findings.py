import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path

import pytest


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
def test_review_findings(tmp_path, review, expected, expected_security):
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "--allow-empty", "-m", "initial"],
        check=True,
        capture_output=True,
    )
    loader = importlib.machinery.SourceFileLoader(
        "zone_tool", str(Path(__file__).resolve().parents[3] / "bin" / "zone-tool")
    )
    spec = importlib.util.spec_from_loader("zone_tool", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)

    if review is not None:
        row = module.record_review(tmp_path, review, zone="zonetool", wo="agent-abc")
        assert row["security"] == expected_security
    assert module.review_findings(tmp_path) == expected
