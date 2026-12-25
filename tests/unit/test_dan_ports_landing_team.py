# codechi:test zut
import pytest

from dan.ports.team import LandingTeam


@pytest.mark.parametrize("name,declared", [
    ("base", None),
    ("line", None),
    ("store", None),
    ("land_file", None),
    ("heads_remote", "str | None"),
    ("local_only", "bool"),
])
def test_landing_team_members(name, declared):
    annotations = {key: str(value).replace("typing.", "") for key, value in LandingTeam.__annotations__.items()}
    if declared is None:
        assert name not in annotations
        assert name not in LandingTeam.__dict__
    else:
        assert annotations.get(name) in (declared, f"<class '{declared}'>")
