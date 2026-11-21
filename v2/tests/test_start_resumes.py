"""start_resumes (work order start-agent-check): a start resumes the recorded conversation when the team resumes, or
when the missing-agent check asked for one resume. Unit tests: the pure function only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.start_resumes import start_resumes  # noqa: E402


@pytest.mark.parametrize("rec, cfg, want", [
    pytest.param({}, {}, False, id="empty"),
    pytest.param({}, {"resume": True}, False, id="team-no-sid"),
    pytest.param({"agents_resume": True}, {}, False, id="agents-no-sid"),
    pytest.param({"sid": ""}, {"resume": True}, False, id="empty-sid"),
    pytest.param({"sid": None, "agents_resume": True}, {"resume": True}, False, id="none-sid"),
    pytest.param({"sid": "s-1"}, {}, False, id="sid-only"),
    pytest.param({"sid": "s-1"}, {"resume": False}, False, id="team-false"),
    pytest.param({"sid": "s-1", "agents_resume": False}, {"resume": False}, False, id="both-false"),
    pytest.param({"sid": "s-1"}, {"resume": True}, True, id="team-true"),
    pytest.param({"sid": "s-1", "agents_resume": True}, {}, True, id="agents-true"),
    pytest.param({"sid": "s-1", "agents_resume": True}, {"resume": False}, True, id="agents-over-team"),
    pytest.param({"sid": "s-1", "agents_resume": True}, {"resume": True}, True, id="both-true"),
])
def test_start_resumes(rec, cfg, want):
    assert start_resumes(rec, cfg) is want
