"""Unit tests for waiting on a promote after a landing bounce."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.bounce_waits import bounce_waits  # noqa: E402


@pytest.mark.parametrize(
    "bounced, last, lab, promoted, expected",
    [
        pytest.param(200.0, 100.0, False, 150.0, True, id="fresh_no_promote"),
        pytest.param(200.0, 100.0, False, 250.0, False, id="fresh_later_promote"),
        pytest.param(100.0, 200.0, False, 0.0, False, id="older_than_activity"),
        pytest.param(200.0, 100.0, True, 0.0, False, id="lab"),
        pytest.param(200.0, 200.0, False, 100.0, True, id="at_last_activity"),
        pytest.param(200.0, 100.0, False, 200.0, False, id="promote_at_bounce"),
        pytest.param(None, 100.0, False, 0.0, False, id="missing_bounce"),
    ],
)
def test_bounce_waits(bounced, last, lab, promoted, expected):
    if bounced is None:
        promote = mock.Mock(return_value=promoted)
        with mock.patch.object(Path, "stat", side_effect=FileNotFoundError):
            assert bounce_waits(Path("/land"), "wo-a", last, lab, promote) is expected
        promote.assert_not_called()
    else:
        with mock.patch.object(Path, "stat", return_value=SimpleNamespace(st_mtime=bounced)):
            assert bounce_waits(Path("/land"), "wo-a", last, lab, lambda: promoted) is expected

