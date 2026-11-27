"""The guard fixture clears cached helper modules left by earlier tests."""

import sys
from types import ModuleType

import pytest


@pytest.fixture
def stand_in(request, monkeypatch):
    module = ModuleType(request.param)
    monkeypatch.setitem(sys.modules, request.param, module)
    return module


@pytest.mark.parametrize(
    "stand_in",
    [
        pytest.param("strip_prefix", id="strip_prefix"),
        pytest.param("joined_line", id="joined_line"),
    ],
    indirect=True,
)
def test_guard_drops_cached_modules(stand_in, guard):
    assert sys.modules.get(stand_in.__name__) is not stand_in
