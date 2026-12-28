import pytest

from dan.landing.approval.approvals_at import approvals_at


@pytest.mark.parametrize(
    "record, expected",
    [
        pytest.param({"commit_id": "C", "zone": "a"}, [{"commit_id": "C", "zone": "a"}], id="commit-zone-match"),
        pytest.param({"commit_id": "C"}, [{"commit_id": "C"}], id="old-form-no-zone"),
        pytest.param({"commit_id": "C", "zone": "b"}, [], id="different-zone"),
        pytest.param({"commit_id": "P", "zone": "a"}, [], id="different-commit"),
        pytest.param(
            {"commit_id": "C", "zone": "a", "published": True},
            [{"commit_id": "C", "zone": "a", "published": True}],
            id="published-included",
        ),
    ],
)
def test_approvals_at(landing_case, record, expected):
    ports, team = landing_case
    ports.files.ensure_folder(team.dir / "approvals")
    team.save_record(team.dir / "approvals/record.json", record)
    assert approvals_at(ports, team, "a", "C") == expected
