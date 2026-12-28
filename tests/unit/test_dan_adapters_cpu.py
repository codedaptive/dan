import ctypes
import importlib
import sys
from unittest.mock import Mock

import dan.adapters.cpu as cpu


def test_rusage_cpu_windows_does_not_load_libraries(monkeypatch):
    load = Mock()
    monkeypatch.setattr(ctypes, "CDLL", load)
    monkeypatch.setattr(sys, "platform", "win32")
    importlib.reload(cpu)
    load.assert_not_called()
    assert cpu.rusage_cpu(123) is None
    load.assert_not_called()
