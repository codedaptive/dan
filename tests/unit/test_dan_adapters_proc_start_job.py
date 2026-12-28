# codechi:test zut
import os
import subprocess
from types import SimpleNamespace

import pytest

from dan.adapters.proc import ProcAdapter
from dan.fakes.kernel32 import FakeKernel32


@pytest.mark.parametrize("windows,options,process_group,session,flags", [
    pytest.param(False, {"new_group": True}, 0, False, 0, marks=pytest.mark.skipif(os.name == "nt", reason="POSIX adapter")),
    pytest.param(False, {}, None, False, 0, marks=pytest.mark.skipif(os.name == "nt", reason="POSIX adapter")),
    pytest.param(False, {"new_group": True, "new_session": True}, None, True, 0, marks=pytest.mark.skipif(os.name == "nt", reason="POSIX adapter")),
    (True, {"new_group": True}, None, False, 0x200),
    (True, {}, None, False, 0),
])
def test_start_job(monkeypatch, windows, options, process_group, session, flags):
    calls = []

    def popen(argv, **kwargs):
        calls.append(kwargs)
        return SimpleNamespace(pid=10, stdout=None)

    monkeypatch.setattr(subprocess, "Popen", popen)
    proc = ProcAdapter(windows=FakeKernel32({})) if windows else ProcAdapter()
    assert proc.start_job(["worker"], stream=False, **options) == 10
    assert calls[0].get("process_group") == process_group
    assert calls[0].get("start_new_session", False) is session
    assert calls[0].get("creationflags", 0) == flags
