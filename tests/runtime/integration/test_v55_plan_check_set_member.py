"""Plan-check counts a request's own work for plain and landing-set requests in real jj repositories."""

import json

import pytest


@pytest.mark.parametrize(
    ("shape", "status"),
    [
        pytest.param("after-merge", 0, id="own-child-of-merge"),
        pytest.param("in-merge", 1, id="own-change-in-merge"),
        pytest.param("moved", 0, id="join-moved"),
        pytest.param("joined-plain", 0, id="joined-plain"),
        pytest.param("joined-set-member", 0, id="joined-set-member"),
        pytest.param("joined-old-record", 0, id="joined-old-record"),
        pytest.param("unjoined-hand-rebased", 0, id="unjoined-hand-rebased"),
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
        if shape in ("joined-plain", "joined-old-record"):
            assert "every changed file is in the plan (2 files)" in result.stdout
        else:
            assert "every changed file is in the plan (1 files)" in result.stdout
        assert not findings.exists()
        if shape == "unjoined-hand-rebased":
            assert "zone.txt" not in result.stdout
