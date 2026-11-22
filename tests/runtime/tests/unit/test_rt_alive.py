"""Pin permission-denied zombie handling from Orc #9397."""

import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize(
    ("stat", "expected"), [("Z+", False), ("S", True)], ids=["zombie", "live"]
)
def test_alive_permission_denied(load_session_module, monkeypatch, stat, expected):
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(os, "kill", Mock(side_effect=PermissionError))
    host = SimpleNamespace(
        os=os,
        sys=sys,
        subprocess=SimpleNamespace(run=Mock(return_value=SimpleNamespace(returncode=0, stdout=stat))),
        _SESSION=Path(__file__).resolve().parents[4] / "bin" / "land_v55" / "session",
    )
    assert load_session_module("rt/alive", host).alive(4242) is expected
