import os
import re
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(
    ("module", "constant", "expected"),
    [
        pytest.param("runtime/_constants", "EXIT_AFTER_H", 1.0, id="runtime-hours"),
        pytest.param("rt/cmd_tick", "EXIT_AFTER", 3600.0, id="tick-seconds"),
    ],
)
def test_idle_exit_default(module, constant, expected, load_session_module, monkeypatch):
    monkeypatch.delenv("CT_EXIT_HOURS", raising=False)
    host = SimpleNamespace(os=os, re=re, HOUR=3600)
    assert getattr(load_session_module(module, host), constant) == expected
