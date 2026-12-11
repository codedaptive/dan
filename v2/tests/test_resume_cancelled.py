"""resume_cancelled (work order start-agent-check): the missing-agent check's resume for this start was cancelled by
confirm_exit to keep background work. Unit tests: the pure function only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.resume_cancelled import resume_cancelled  # noqa: E402

START = 1_000_000.0
NOW = START + 100
CANCELLED = {"starting_at": START, "agents_resumed": START, "stopping_at": None, "bg_until": NOW + 500}


@pytest.mark.parametrize("rec, want", [
    pytest.param(CANCELLED, True, id="cancelled"),
    pytest.param({k: v for k, v in CANCELLED.items() if k != "stopping_at"}, True, id="no-stopping-field"),
    pytest.param({**CANCELLED, "stopping_at": NOW - 5}, False, id="exit-pending"),
    pytest.param({**CANCELLED, "bg_until": None}, False, id="no-hold"),
    pytest.param({k: v for k, v in CANCELLED.items() if k != "bg_until"}, False, id="no-hold-field"),
    pytest.param({**CANCELLED, "bg_until": NOW}, False, id="hold-over"),
    pytest.param({**CANCELLED, "bg_until": NOW - 60}, False, id="hold-over-long-ago"),
    pytest.param({**CANCELLED, "agents_resumed": None}, False, id="no-resume"),
    pytest.param({k: v for k, v in CANCELLED.items() if k != "agents_resumed"}, False, id="no-resume-field"),
    pytest.param({**CANCELLED, "starting_at": START + 50}, False, id="earlier-start"),
    pytest.param({}, False, id="empty"),
])
def test_resume_cancelled(rec, want):
    assert resume_cancelled(rec, NOW) is want
