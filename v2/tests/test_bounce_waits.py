"""Unit tests for waiting on a promote after a landing bounce."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.bounce_waits import bounce_waits  # noqa: E402


def test_fresh_bounce_without_later_promote_waits():
    with mock.patch.object(Path, "stat", return_value=SimpleNamespace(st_mtime=200.0)):
        assert bounce_waits(Path("/land"), "wo-a", 100.0, False, lambda: 150.0) is True


def test_fresh_bounce_with_later_promote_does_not_wait():
    with mock.patch.object(Path, "stat", return_value=SimpleNamespace(st_mtime=200.0)):
        assert bounce_waits(Path("/land"), "wo-a", 100.0, False, lambda: 250.0) is False


def test_bounce_older_than_activity_does_not_wait():
    with mock.patch.object(Path, "stat", return_value=SimpleNamespace(st_mtime=100.0)):
        assert bounce_waits(Path("/land"), "wo-a", 200.0, False, lambda: 0.0) is False


def test_missing_bounce_does_not_wait_or_read_promote():
    promoted = mock.Mock(return_value=0.0)
    with mock.patch.object(Path, "stat", side_effect=FileNotFoundError):
        assert bounce_waits(Path("/land"), "wo-a", 100.0, False, promoted) is False
    promoted.assert_not_called()


def test_lab_does_not_wait_for_promote_after_bounce():
    with mock.patch.object(Path, "stat", return_value=SimpleNamespace(st_mtime=200.0)):
        assert bounce_waits(Path("/land"), "wo-a", 100.0, True, lambda: 0.0) is False


def test_bounce_at_last_activity_still_waits():
    with mock.patch.object(Path, "stat", return_value=SimpleNamespace(st_mtime=200.0)):
        assert bounce_waits(Path("/land"), "wo-a", 200.0, False, lambda: 100.0) is True


def test_promote_at_bounce_time_ends_wait():
    with mock.patch.object(Path, "stat", return_value=SimpleNamespace(st_mtime=200.0)):
        assert bounce_waits(Path("/land"), "wo-a", 100.0, False, lambda: 200.0) is False
