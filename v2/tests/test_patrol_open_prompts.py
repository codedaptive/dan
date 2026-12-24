from types import SimpleNamespace

import pytest

from dan.patrol.open_prompts import open_prompts


@pytest.mark.parametrize(
    "seats,status,st,expected",
    [
        pytest.param(
            [("alpha", "Alpha")], {"alpha": "idle"}, {"alpha": {"prompt_first_seen": 400}},
            ["PERMISSION PROMPT: Alpha has had a permission prompt open 10 min"], id="600-seconds",
        ),
        pytest.param(
            [("alpha", "Alpha")], {"alpha": "idle"}, {"alpha": {"prompt_first_seen": 879}},
            ["PERMISSION PROMPT: Alpha has had a permission prompt open 2 min"], id="121-seconds",
        ),
        pytest.param(
            [("alpha", "Alpha")], {"alpha": "idle"}, {"alpha": {"prompt_first_seen": 880}},
            [], id="120-seconds",
        ),
        pytest.param(
            [("alpha", "Alpha")], {"alpha": "idle"}, {"alpha": {"prompt_first_seen": 940}},
            [], id="60-seconds",
        ),
        pytest.param(
            [("alpha", "Alpha")], {"alpha": "absent"}, {"alpha": {"prompt_first_seen": 400}},
            [], id="absent-old-record",
        ),
        pytest.param(
            [("alpha", "Alpha")], {"alpha": "idle"}, {}, [], id="no-record",
        ),
        pytest.param(
            [("alpha", "Alpha")], {"alpha": "idle"}, {"alpha": {"prompt_first_seen": None}},
            [], id="none-first-seen",
        ),
        pytest.param(
            [("zeta", "Zeta"), ("alpha", "Alpha")], {"alpha": "idle", "zeta": "working"},
            {"alpha": {"prompt_first_seen": 879}, "zeta": {"prompt_first_seen": 400}},
            ["PERMISSION PROMPT: Zeta has had a permission prompt open 10 min",
             "PERMISSION PROMPT: Alpha has had a permission prompt open 2 min"], id="sessions-order",
        ),
    ],
)
def test_open_prompts(seats, status, st, expected):
    team = SimpleNamespace(sessions=lambda: [SimpleNamespace(key=key, display=display) for key, display in seats])
    assert open_prompts(team, status, st, 1000) == expected
