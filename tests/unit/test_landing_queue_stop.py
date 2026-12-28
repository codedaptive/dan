# codechi:test zut
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.positions.queue_stop import queue_stop
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize("record,log,expected", [
    pytest.param(None, None, {"stopped": False, "record": None, "stop_line": None,
                             "stop_line_last": False, "logged_at": None}, id="no-files"),
    pytest.param('{"time":"today","current":{"wo":"w1"},"recorded":{"wo":"w2"}}',
                 "earlier landing queue stopped\n  landing queue stopped again  \nnext\n\n",
                 {"stopped": True, "record": {"time": "today", "current": {"wo": "w1"},
                                              "recorded": {"wo": "w2"}},
                  "stop_line": "landing queue stopped again", "stop_line_last": False,
                  "logged_at": 1234567890.0}, id="stopped-followed-by-lines"),
    pytest.param(None, "first\n  landing queue stopped now  \n  \n",
                 {"stopped": False, "record": None, "stop_line": "landing queue stopped now",
                  "stop_line_last": True, "logged_at": 1234567890.0}, id="stop-line-last"),
    pytest.param(None, "running\nfinished\n",
                 {"stopped": False, "record": None, "stop_line": None,
                  "stop_line_last": False, "logged_at": 1234567890.0}, id="no-stop-line"),
    pytest.param("not json", None,
                 {"stopped": True, "record": None, "stop_line": None,
                  "stop_line_last": False, "logged_at": None}, id="invalid-record"),
    pytest.param("[]", None,
                 {"stopped": True, "record": None, "stop_line": None,
                  "stop_line_last": False, "logged_at": None}, id="non-object-record"),
])
def test_queue_stop(ports, monkeypatch, record, log, expected):
    team = SimpleNamespace(dir=Path("/team"))
    ports.files.ensure_folder(team.dir)
    if record is not None:
        ports.files.write_text(team.dir / "v55-stopped.json", record)
    if log is not None:
        ports.files.write_text(team.dir / "queue-run.log", log)
        ports.files.set_times_ns(team.dir / "queue-run.log", 1234567890000000000, 1234567890000000000)
    for name in ("write", "write_text", "write_atomic", "append", "remove", "remove_tree",
                 "move_atomic", "ensure_folder", "touch", "set_times_ns", "set_times", "chmod",
                 "symlink", "hardlink", "copy_metadata_and_bytes", "clone_tree", "write_locked",
                 "temporary_folder", "discard_folder"):
        monkeypatch.setattr(ports.files, name, Mock(side_effect=AssertionError("queue_stop must not write")))
    assert queue_stop(ports, team) == expected
