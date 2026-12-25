# codechi:test zut
from pathlib import Path

import pytest

from dan.model.team_refusal import team_refusal


@pytest.mark.parametrize("caller,expected", [
    (None, "CODETEAM_TEAM is unset or empty: /scratch/team.toml is team sample"),
    ("", "CODETEAM_TEAM is unset or empty: /scratch/team.toml is team sample"),
    ("other", "CODETEAM_TEAM=other is not team sample of /scratch/team.toml"),
    ("sample", None),
])
def test_team_refusal(caller, expected):
    assert team_refusal(caller, "sample", Path("/scratch/team.toml")) == expected
