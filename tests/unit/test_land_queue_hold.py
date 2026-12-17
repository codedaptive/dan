# codechi:test zit
"""A hold records its session, reason and time, and a refusal never changes the entry."""
import json
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.landing.queue.commands import cmd_land_hold
from dan.landing.queue import commands as queue_commands
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports


def die(message, code=5):
    print(message, file=sys.stderr)
    raise SystemExit(code)


@pytest.mark.parametrize("because,release,initial,expected_hold,expected_out,exit_code", [
    pytest.param("quiet window", False, None,
                 {"by": "Orc-Moot", "at": "2026-11-21T12:41:00-06:00", "because": "quiet window"},
                 "w: held (quiet window)\n", None, id="hold"),
    pytest.param(None, True, {"by": "Orc-Moot", "at": "2026-11-21T12:18:00-06:00", "because": "quiet window"},
                 None, "w: released\n", None, id="release"),
    pytest.param(None, False, None, None, "", 2, id="reason-required"),
])
def test_cmd_land_hold(capsys, because, release, initial, expected_hold, expected_out, exit_code):
    team = SimpleNamespace(dir=Path("/land"))
    path = team.dir / "queue" / "01-w.json"
    ports = queue_ports(path.parent)
    entry = {"wo": "w", "wos": ["w"], "review": "land", "queued": "2026"}
    if initial is not None:
        entry["hold"] = initial
    original = json.dumps(entry)
    ports.files.write_text(path, original)
    ports.actor = "Orc-Moot"
    ports.now = lambda: "2026-11-21T12:41:00-06:00"
    hold = partial(cmd_land_hold, ports=ports)
    args = SimpleNamespace(wo="w", because=because, release=release)
    if exit_code is not None:
        with pytest.raises(SystemExit) as exc:
            hold(team, args)
        assert exc.value.code == exit_code
        captured = capsys.readouterr()
        assert "land-hold w --because" in captured.err
        assert "land-hold w --release" in captured.err
        assert ports.files.read_text(path) == original
    else:
        hold(team, args)
        captured = capsys.readouterr()
        entry = json.loads(ports.files.read_text(path))
        if expected_hold is None:
            assert "hold" not in entry
        else:
            assert entry["hold"] == expected_hold
    assert captured.out == expected_out


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_commands, 'now')
