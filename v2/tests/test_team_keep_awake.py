import pytest

from dan.team.team import Team
from dan.testing.team import SAVE_PUSH_OFF


@pytest.mark.parametrize(
    ("assistants", "expected"),
    [
        ({"dir": {"agent": "director"}}, {"orc", "dir"}),
        ({"design": {"role": "Designer"}, "plain": {}}, {"orc", "design"}),
    ],
    ids=("director", "designer-and-plain"),
)
def test_keep_awake(tmp_path, team_inputs, assistants, expected):
    team = Team(*team_inputs(tmp_path, assistants=assistants), SAVE_PUSH_OFF)
    assert team.keep_awake() == expected
