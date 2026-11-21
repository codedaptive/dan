"""agent_check_action: the decision for a start's missing-agent check."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.agent_check_action import agent_check_action  # noqa: E402

START = 1_000_000.0


@pytest.mark.parametrize(
    "record, missing, expected",
    [
        pytest.param({"starting_at": START, "agents_checked": START}, ["test-runner"], None, id="checked_missing"),
        pytest.param({"starting_at": START, "agents_checked": START}, [], None, id="checked_ok"),
        pytest.param({"starting_at": START, "agents_checked": START, "agents_resumed": START - 60},
                     ["test-runner"], None, id="checked_resumed"),
        pytest.param({}, ["a"], None, id="no_start"),
        pytest.param({"starting_at": START}, [], "ok", id="ok"),
        pytest.param({"starting_at": START, "agents_checked": START - 60, "agents_resumed": START - 60},
                     [], "ok", id="ok_after_resume"),
        pytest.param({"starting_at": START}, ["test-runner"], "resume", id="first_missing"),
        pytest.param({"starting_at": START, "agents_checked": START - 600, "agents_resumed": None},
                     ["a", "b"], "resume", id="later_missing"),
        pytest.param({"starting_at": START, "agents_checked": START - 60, "agents_resumed": START - 60},
                     ["test-runner"], "alert", id="missing_after_resume"),
    ],
)
def test_agent_check_action(record, missing, expected):
    if expected is None:
        assert agent_check_action(record, missing) is None
    else:
        assert agent_check_action(record, missing) == expected
