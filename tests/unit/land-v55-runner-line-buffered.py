#!/opt/homebrew/bin/python3 -u
"""Runner output is line-buffered before the runner begins work."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_runner_line_buffered", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class _Sentinel(Exception):
    pass


@pytest.mark.parametrize("runner", ["queue", "recheck", "validate"])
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
