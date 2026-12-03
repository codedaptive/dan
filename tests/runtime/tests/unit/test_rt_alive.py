"""alive reads another user's process through pid_alive, which handles zombies."""

import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize(
    ("stat", "expected"), [(5, False), (2, True)], ids=["zombie", "live"]
)
def test_alive_permission_denied(load_session_module, monkeypatch, stat, expected):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[4] / "share"))
    import codeteam_pid_alive

    monkeypatch.setattr(codeteam_pid_alive, "_read_proc", lambda pid: (stat, 0))
    monkeypatch.setattr(os, "kill", Mock(side_effect=PermissionError))
    host = SimpleNamespace(
        os=os,
        sys=sys,
        _SESSION=Path(__file__).resolve().parents[4] / "bin" / "land_v55" / "session",
    )
    assert load_session_module("rt/alive", host).alive(4242) is expected
