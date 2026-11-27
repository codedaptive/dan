"""Marked sessions wait for views and drafts before restarting."""
import pytest

from codeteam2.scheduler.restart_marked import restart_marked

# A large clock keeps absent stopping_at outside the stop grace period.
NOW = 1_800_000_000.0


@pytest.mark.parametrize("rec, expected", [
    pytest.param({"restart_pending": True}, [("restart", "s1")], id="control"),
    pytest.param({"restart_pending": True, "view": "request-lead"}, [], id="view"),
    pytest.param({"restart_pending": True, "draft_since": NOW - 1}, [], id="draft"),
])
def test_restart_marked(rec, expected):
    assert restart_marked(["s1"], {"s1": "idle"}, {}, {"s1": rec}, NOW) == expected
