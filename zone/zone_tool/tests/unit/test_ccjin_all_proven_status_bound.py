import subprocess
from types import SimpleNamespace

import pytest

import zone_tool.ccjin_all_proven as all_proven
import zone_tool.ccjin_json as json_module


@pytest.mark.parametrize("setting,expected", [
    pytest.param(None, 10.0, id="default"),
    pytest.param("3", 3.0, id="configured"),
])
def test_ccjin_all_proven_status_bound(setting, expected, tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_TEST_GROUP", "unit")
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.delenv("CODETEAM_OWNS", raising=False)
    if setting is None:
        monkeypatch.delenv("CODETEAM_CCJIN_STATUS_WAIT", raising=False)
    else:
        monkeypatch.setenv("CODETEAM_CCJIN_STATUS_WAIT", setting)
    calls = []

    class Process:
        pid = 12345
        def __init__(self, argv, **kwargs):
            self.argv = argv

        def communicate(self, timeout=None):
            if timeout is not None:
                calls.append((self.argv[1:], timeout))
                raise subprocess.TimeoutExpired("ccjin", timeout)
            return "", None

        def wait(self, timeout=None):
            calls.append((self.argv[1:], timeout))
            raise subprocess.TimeoutExpired("ccjin", timeout)

    monkeypatch.setattr(json_module, "subprocess", SimpleNamespace(
        Popen=Process, PIPE=subprocess.PIPE, TimeoutExpired=subprocess.TimeoutExpired))
    monkeypatch.setattr(json_module.os, "killpg", lambda pid, sig: None)
    assert all_proven.ccjin_all_proven(tmp_path, "pkg/sub") is False
    assert calls == [(["status", "--level", "unit", "pkg/sub", "--json"], expected)]
