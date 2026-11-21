#!/opt/homebrew/bin/python3 -u
"""Runner output is line-buffered before the runner begins work. queue-run's is proven on a real child process by
zone/tests/integration/test_land_v55_runner_stdout_live.py."""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_runner_line_buffered")


class _Sentinel(Exception):
    pass


@pytest.mark.parametrize("runner", ["recheck", "validate"])
def test_runner_line_buffers_before_work(runner):
    events = []

    def work(*args):
        events.append("work")
        raise _Sentinel

    team_dir = MagicMock()
    team_dir.__truediv__.return_value.open.side_effect = work
    team = SimpleNamespace(dir=team_dir)
    with patch.object(cl, "line_buffered_stdout", side_effect=lambda: events.append("line_buffered")), \
            patch.object(cl, "drive_buildq_restart", side_effect=work):
        with pytest.raises(_Sentinel):
            getattr(cl, f"cmd_{runner}_run")(team, SimpleNamespace(once=True))
    assert events == ["line_buffered", "work"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
