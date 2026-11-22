"""Plan-check command joined to real jj diffs and persisted findings."""

import json

import pytest


@pytest.mark.parametrize(
    ("planned", "status"),
    [
        pytest.param(["planned.txt"], 1, id="unplanned-file"),
        pytest.param(["planned.txt", "unplanned.txt"], 0, id="all-planned"),
    ],
)
def test_plan_check_jj_diff(plan_check_case, planned, status):
    result, team = plan_check_case(planned)
    assert result.returncode == status, result.stderr
    if status:
        assert "unplanned-file unplanned.txt:" in result.stdout
        items = json.loads((team / "land/findings/job.json").read_text())
        assert len(items) == 1
        assert {key: items[0][key] for key in ("id", "by", "kind", "where", "state")} == {
            "id": "job#1",
            "by": "plan-check",
            "kind": "unplanned-file",
            "where": "unplanned.txt",
            "state": "refused",
        }
        assert all(item["where"] != "planned.txt" for item in items)
    else:
        assert all(token in result.stdout for token in ("plan-check job:", "2 files"))
        assert not (team / "land/findings").exists()
