"""Plan-check counts only a landing-set member's work in a real jj repository."""

import json

import pytest


@pytest.mark.parametrize(
    ("shape", "status"),
    [
        pytest.param("after-merge", 0, id="own-child-of-merge"),
        pytest.param("in-merge", 1, id="own-change-in-merge"),
        pytest.param("moved", 0, id="join-moved"),
    ],
)
def test_plan_check_set_member(set_member_plan_check, shape, status):
    result, team = set_member_plan_check(shape)
    assert result.returncode == status, (result.stdout, result.stderr)
    findings = team / "land/findings/job.json"
    assert "partner.txt" not in result.stdout
    if status:
        assert "unplanned-file inmerge.txt:" in result.stdout
        items = json.loads(findings.read_text())
        assert [(item["kind"], item["where"]) for item in items] == [("unplanned-file", "inmerge.txt")]
    else:
        assert "every changed file is in the plan (1 files)" in result.stdout
        assert not findings.exists()
